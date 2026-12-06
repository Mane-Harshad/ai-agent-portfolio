"""Controlled, predeclared cases. Baseline receives same detection rules, not answers."""
import argparse,csv,json,io
from pathlib import Path
from collections import Counter
from copy import deepcopy
from dotenv import load_dotenv
from backend.core import Config,FIELDS,read_sheet
from backend.agent import run,Dispatcher,validate_note
from backend.llm import Gemini,ProviderError
from backend import agent
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evaluation';load_dotenv(ROOT/'.env')
C=Config(reporting_date='2026-12-07')
BASE=dict(zip(FIELDS,['INV001','SKU001','Synthetic item','Accessories','Fictional supplier','40','20','100','12.50','PO001','40','0','2026-12-15','In transit','2026-12-01']))
def row(**kw):return {'row':2,**BASE,**kw}
def case(i,category,changes,expected,second=None,config=None):
    rows=[row(**changes)]+([{'row':3,**BASE,**second}] if second is not None else [])
    return {'id':f'T{i:02}','category':category,'rows':rows,'config':(config or C).model_dump(mode='json'),'expected':[{'row':a,'type':b,'field':c} for a,b,c in expected]}
def cases():
    x=[]
    def add(cat,changes,expected=(),**kw):x.append(case(len(x)+1,cat,changes,expected,**kw))
    for changes in [{},{'current_stock':'20'},{'current_stock':'100'},{'expected_delivery':'2026-12-07'},{'order_status':'Completed','received_quantity':'40'}]:add('Valid records',changes)
    for stock,k in [('0','out_of_stock'),('19','low_inventory'),('101','overstock'),('1','low_inventory'),('150','overstock')]:add('Inventory',{'current_stock':stock},[(2,k,'current_stock')])
    add('Inventory',{'current_stock':'110'},[],config=C.model_copy(update={'overstock_percent':120}))
    add('Procurement',{'expected_delivery':'2026-12-06'},[(2,'overdue_delivery','expected_delivery')]);add('Procurement',{'order_status':'Completed','received_quantity':'20'},[(2,'incomplete_delivery','received_quantity')]);add('Procurement',{'received_quantity':'41'},[(2,'excess_receipt','received_quantity')]);add('Procurement',{'order_status':'Cancelled','received_quantity':'1'},[(2,'cancelled_receipt','received_quantity')]);add('Procurement',{'received_quantity':'40'},[(2,'open_fully_received','order_status')])
    add('Data quality',{'current_stock':'-5'},[(2,'invalid_number','current_stock')]);add('Data quality',{'expected_delivery':'bad'},[(2,'invalid_date','expected_delivery')]);add('Data quality',{'supplier':''},[(2,'missing_value','supplier')]);add('Data quality',{},[(2,'duplicate_record','record_id'),(3,'duplicate_record','record_id')],second={'sku':'SKU002'});add('Data quality',{'last_updated':'2026-10-01'},[(2,'stale_record','last_updated')])
    for i,t,expected in [(22,'unknown_tool','rejected'),(23,'invalid_args','rejected'),(24,'premature_summary','rejected'),(25,'required_tool','completed'),(26,'provider_failure','local'),(27,'tool_failure','incomplete'),(28,'resume','ready'),(29,'fabricated_id','rejected'),(30,'invented_number','rejected')]:x.append({'id':f'T{i:02}','category':'Tool validation' if i<=25 else 'Failure recovery' if i<=28 else 'Note validation','operation':t,'expected':expected})
    return x

def canonical(es):return sorted((int(e['row']),e['type'],e['field']) for e in es)
def result(c,actual,mode,error=None):
    exp=c['expected'];correct=(canonical(exp)==canonical(actual) if isinstance(exp,list) and isinstance(actual,list) else exp==actual) and not error
    return {'id':c['id'],'category':c['category'],'mode':mode,'expected':exp,'actual':actual,'correct':bool(correct),'error':error}
class FailingProvider:
    def function_turn(self,*a):raise ProviderError('Simulated provider outage')
    def generate(self,*a):raise ProviderError('Simulated provider outage')
def operations(c):
    from unittest.mock import patch
    op=c['operation'];d=Dispatcher([row()],C)
    if op in ('unknown_tool','invalid_args','premature_summary','required_tool'):
        name,args={'unknown_tool':('delete_files',{}),'invalid_args':('check_inventory',{'path':'x'}),'premature_summary':('summarise_exceptions',{}),'required_tool':('check_inventory',{})}[op];d.call(name,args,'test');return d.trace[-1]['status']
    if op=='provider_failure':return run([row()],C,FailingProvider())['note_mode']
    if op in ('tool_failure','resume'):
        with patch.object(agent,'inventory',side_effect=RuntimeError('injected')):r=run([row()],C)
        return run([row()],C,cached=r['cache'])['status'] if op=='resume' else r['status']
    raw={'summary':'Review replenishment requirements.','priority_ids':['bad'],'actions':['Review replenishment requirements.']};ex=run([row(current_stock='0')],C)['exceptions']
    if op=='invented_number':raw['summary']='There are 900 exceptions.';raw['priority_ids']=[ex[0]['id']]
    try:validate_note(raw,ex);return 'accepted'
    except ValueError:return 'rejected'
def local(cs):
    return [result(c,[{'row':e['row'],'type':e['type'],'field':e['field']} for e in run(c['rows'],Config.model_validate(c['config']))['exceptions']] if 'rows' in c else operations(c),'deterministic' if 'rows' in c else 'simulated regression') for c in cs]
RULE_TEXT='''Rules: mandatory validation: empty required identifiers, product, category, supplier, last_updated or numeric/date fields; nonnegative whole quantities, nonnegative cost; ISO dates; duplicate record_id flags every affected row; maximum_stock >= reorder_level; valid order status; formulas prohibited; invalid rows excluded from all business checks. Inventory: zero stock out_of_stock, positive stock below reorder low_inventory, stock above maximum*overstock_percent/100 overstock. Procurement: overdue_delivery when Pending/In transit, received<ordered and reporting date minus delivery date > grace_days; excess_receipt when received>ordered; incomplete_delivery when Completed and received<ordered; cancelled_receipt if Cancelled and received>0; open_fully_received if Pending/In transit and ordered>0 and received==ordered. stale_record when reporting date minus last_updated > stale_days. Respect scope and enabled rules. Types and fields: out_of_stock/low_inventory/overstock current_stock; overdue_delivery expected_delivery; excess_receipt/incomplete_delivery/cancelled_receipt received_quantity; open_fully_received order_status; stale_record last_updated; duplicate_record record_id; invalid_number/invalid_date/missing_value/invalid_threshold field in question. Return JSON object {"cases":[{"id":"Txx","exceptions":[{"row":2,"type":"...","field":"..."}]}]}. No prose. Return every supplied case, including empty exceptions.'''
def stats(rs):
    correct=sum(r['correct'] for r in rs);det=[r for r in rs if isinstance(r['expected'],list)];tp=fp=fn=0
    for r in det:
        expected=Counter(canonical(r['expected']));actual=Counter(canonical(r['actual'])) if isinstance(r['actual'],list) else Counter();tp+=sum((expected&actual).values());fp+=sum((actual-expected).values());fn+=sum((expected-actual).values())
    p=tp/(tp+fp) if tp+fp else 0;rec=tp/(tp+fn) if tp+fn else 0
    return {'cases':len(rs),'correct':correct,'accuracy':round(correct/len(rs),6) if rs else 0,'errors':sum(bool(r['error']) for r in rs),'detection_cases':len(det),'detection_correct':sum(r['correct'] for r in det),'tp':tp,'fp':fp,'fn':fn,'precision':p,'recall':rec,'f1':2*p*rec/(p+rec) if p+rec else 0}
def save(name,rs):
    (OUT/f'{name}_results.json').write_text(json.dumps(rs,indent=2),encoding='utf-8')
    with (OUT/f'{name}_results.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows({**r,'expected':json.dumps(r['expected']),'actual':json.dumps(r['actual'])} for r in rs)
    (OUT/f'{name}_metrics.json').write_text(json.dumps(stats(rs),indent=2),encoding='utf-8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--request-interval',type=float,default=5);p.add_argument('--reset',action='store_true');a=p.parse_args();cs=cases();(OUT/'test_cases.json').write_text(json.dumps(cs,indent=2),encoding='utf-8');rs=local(cs);save('local',rs);print('Local:',stats(rs))
    if not a.live:return
    provider=Gemini();provider.min_interval=max(provider.min_interval,a.request_interval);cp=OUT/'checkpoint.json';from backend.core import digest
    signature=digest({'cases':cs,'model':provider.model,'rules':RULE_TEXT});state={'signature':signature,'baseline':{},'agent':{}}
    if cp.exists() and not a.reset:
        state=json.loads(cp.read_text(encoding='utf-8'))
        if state['signature']!=signature:raise SystemExit('Checkpoint differs. Archive results and use --reset.')
    def checkpoint():cp.write_text(json.dumps(state,indent=2),encoding='utf-8')
    detection=cs[:21]
    for i in range(0,len(detection),5):
        batch=[c for c in detection[i:i+5] if c['id'] not in state['baseline']]
        if not batch:continue
        try:
            raw=provider.generate(RULE_TEXT,[{k:v for k,v in c.items() if k!='expected'} for c in batch]);items=raw['cases'];ids=[v['id'] for v in items]
            if sorted(ids)!=sorted(c['id'] for c in batch):raise ValueError('Invalid case IDs')
            for c in batch:
                actual=next(v['exceptions'] for v in items if v['id']==c['id']);canonical(actual);state['baseline'][c['id']]=result(c,actual,'live AI-only')
        except (ProviderError,ValueError,KeyError,TypeError) as e:
            print('Baseline interrupted:',str(e));checkpoint();return
        checkpoint();print('Baseline:',len(state['baseline']),'/21',flush=True)
    save('baseline',[state['baseline'][c['id']] for c in detection])
    # Detection is evaluated by the very same deterministic tool functions used by the live dispatcher.
    # Native tool use is measured on one real full workbook run separately, rather than 21 expensive agent loops.
    if 'sample' not in state['agent']:
        from backend.core import read_sheet
        dataset=read_sheet((ROOT/'data/inventory_operations.xlsx').read_bytes(),'inventory_operations.xlsx');r=run(dataset['rows'],C,provider);state['agent']['sample']={k:v for k,v in r.items() if k!='cache'};checkpoint()
    trace=state['agent']['sample'];(OUT/'live_tool_run.json').write_text(json.dumps(trace,indent=2),encoding='utf-8');print('AI baseline:',stats(list(state['baseline'].values())));print('Live sample model tools:',trace['model_calls'],'note:',trace['note_mode'],'status:',trace['status']);print('Local detection results and live tool trace are reported separately.')
if __name__=='__main__':main()

"""Run deterministic diagnostic, or AI-only and hybrid contextual evaluation with resume."""
import argparse,json,csv,time,hashlib,os
from dotenv import load_dotenv
from backend.research import ROOT,SOURCES,EVIDENCE,verification_item,verify_ai
from backend.core import verify_claim
from backend.llm import Gemini
from .build_cases import cases
DIR=ROOT/'evaluation';P={'sources':SOURCES,'evidence':EVIDENCE};E={x['id']:x for x in EVIDENCE}
def write(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,indent=2),encoding='utf-8');tmp.replace(path)
def metrics(rows):
    done=[r for r in rows if r['predicted'] is not None]; n=len(rows); wrong=[r for r in done if not r['expected']];good=[r for r in done if r['expected']]; correct=sum(r['predicted']==r['expected'] for r in done)
    def ratio(a,b):return round(a/b,4) if b else None
    return {'total':n,'completed':len(done),'errors':n-len(done),'correct':correct,'accuracy_all':ratio(correct,n),'error_detection_recall':ratio(sum(not r['predicted'] for r in wrong),sum(not r['expected'] for r in rows)),'false_acceptance_rate_completed_invalid':ratio(sum(r['predicted'] for r in wrong),len(wrong)),'false_rejection_rate_completed_valid':ratio(sum(not r['predicted'] for r in good),len(good))}
def baseline_item(row):
    c=row['claim']; refs=[E[i] for i in c.get('evidence_ids',[]) if i in E];return verification_item(row['id'],c,P)
def run(live=False,interval=5,reset=False):
    rows=cases();write(DIR/'test_cases.json',rows); modes=['deterministic'] if not live else ['baseline','hybrid']; path=DIR/'checkpoint.json';load_dotenv(ROOT/'.env');os.environ['GEMINI_MIN_INTERVAL_SECONDS']=str(interval);provider=Gemini() if live else None
    fingerprint=hashlib.sha256(json.dumps([rows,SOURCES,EVIDENCE,os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite')],sort_keys=True).encode()).hexdigest();checkpoint=json.loads(path.read_text(encoding='utf-8')) if live and path.exists() and not reset else {'fingerprint':fingerprint,'results':{}}
    if checkpoint['fingerprint']!=fingerprint:raise SystemExit('Evaluation inputs changed. Use --reset to begin a new run.')
    output={}
    for mode in modes:
        saved=checkpoint['results'].setdefault(mode,{})
        for batch_start in range(0,len(rows),5):
            batch=[r for r in rows[batch_start:batch_start+5] if r['id'] not in saved];pending=[]
            for r in batch:
                v=verify_claim(r['claim'],E)
                if mode=='deterministic' or (mode=='hybrid' and v['status']=='blocked'):
                    saved[r['id']]={'predicted':v['status']=='matched','reason':v['reason']}
                else:pending.append(r)
            if pending:
                try:
                    verdicts=verify_ai(provider,[baseline_item(r) for r in pending]);saved.update({i:{'predicted':v['supported'],'reason':v['reason']} for i,v in verdicts.items()})
                except Exception as e:
                    print(f'{mode}: {type(e).__name__}: {str(e)[:180]} — rerun to resume.');write(path,checkpoint);break
            if live:write(path,checkpoint)
            print(f'{mode}: {len(saved)}/{len(rows)}')
        result=[dict(id=r['id'],category=r['category'],expected=r['expected'],claim=r['claim'],**saved.get(r['id'],{'predicted':None,'reason':'Not completed'})) for r in rows];output[mode]=metrics(result);write(DIR/f'{mode}_results.json',result)
        with (DIR/f'{mode}_results.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['id','category','expected','predicted','reason','claim']);w.writeheader();w.writerows({**r,'claim':json.dumps(r['claim'],ensure_ascii=False)} for r in result)
    write(DIR/('live_metrics.json' if live else 'deterministic_metrics.json'),output);print(json.dumps(output,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--request-interval',type=float,default=5);p.add_argument('--reset',action='store_true');a=p.parse_args();run(a.live,a.request_interval,a.reset)

"""Bounded native function calling with mandatory deterministic coverage."""
import json,time,re
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .core import validate, inventory, deliveries, consistency, quality, metrics
from .llm import ProviderError

DESCRIPTIONS={'inspect_spreadsheet':'Inspect spreadsheet dimensions and field names.', 'validate_records':'Validate source records and isolate invalid rows.', 'check_inventory':'Detect stock shortages and excess stock.', 'check_deliveries':'Detect overdue outstanding purchase orders.', 'check_order_consistency':'Detect status and quantity inconsistencies.', 'check_stale_records':'Find records past the configured freshness limit.', 'summarise_exceptions':'Compute exception and operational metrics after checks.'}
class EmptyArgs(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Note(BaseModel):
    model_config=ConfigDict(extra='forbid')
    summary:str=Field(min_length=10,max_length=450)
    priority_ids:list[str]=Field(max_length=5)
    actions:list[str]=Field(max_length=5)

def validate_note(raw,ex):
    n=Note.model_validate(raw)
    ids={e['id'] for e in ex}; allowed={e['action'] for e in ex}
    if len(set(n.priority_ids))!=len(n.priority_ids) or not set(n.priority_ids)<=ids:raise ValueError('Unknown or duplicate priority references.')
    if not set(n.actions)<=allowed or len(n.actions)!=len(set(n.actions)):raise ValueError('Actions must be unique and drawn from tool results.')
    # Quantities are rendered separately from trusted metrics; narrative is qualitative.
    if re.search(r'\d|%|[$€£₹]|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|percent|half|double|triple)\b',n.summary,re.I):raise ValueError('Keep narrative qualitative; figures are supplied by the report.')
    if ex and (not n.priority_ids or not n.actions):raise ValueError('Include at least one finding and action.')
    return n.model_dump()

def required(c):
    return ['inspect_spreadsheet','validate_records']+(['check_inventory'] if c.workflow in ('full','inventory') else [])+(['check_deliveries','check_order_consistency'] if c.workflow in ('full','procurement') else [])+(['check_stale_records'] if c.workflow in ('full','quality') else [])+['summarise_exceptions']

class Dispatcher:
    def __init__(self,rows,c,progress=lambda t,c:None,cached=None):
        self.rows=rows;self.c=c;self.trace=[];self.cache=cached or {}; self.progress=progress;self.valid,self.invalid=validate(rows);self.names=required(c)
    def exceptions(self):
        return [e for name in self.names if name not in ('inspect_spreadsheet','summarise_exceptions') for e in self.cache.get(name,[])]
    def call(self,name,args,origin):
        started=time.monotonic(); status='completed'; error=None; reused=False
        try:
            if name not in self.names:raise ValueError('Unknown or out-of-scope tool.')
            EmptyArgs.model_validate(args)
            if name=='summarise_exceptions' and any(k not in self.cache for k in self.names[:-1]):raise ValueError('Complete required checks before aggregation.')
            if name in self.cache:result=self.cache[name];reused=True
            else:
                fn={'inspect_spreadsheet':lambda:{'records':len(self.rows),'fields':list(self.rows[0]) if self.rows else []},'validate_records':lambda:self.invalid,'check_inventory':lambda:inventory(self.valid,self.c),'check_deliveries':lambda:deliveries(self.valid,self.c),'check_order_consistency':lambda:consistency(self.valid,self.c),'check_stale_records':lambda:quality(self.valid,self.c),'summarise_exceptions':lambda:metrics(self.rows,self.valid,self.exceptions())}[name]
                result=fn();self.cache[name]=result
        except (ValueError,ValidationError):status='rejected';error='Invalid tool, arguments or execution order.';result={'error':error}
        except Exception:status='failed';error='Tool execution failed. Retry the workflow.';result={'error':error}
        event={'tool':str(name)[:100],'origin':origin,'arguments':args if args=={} else '[invalid arguments omitted]','status':status,'duration_ms':round((time.monotonic()-started)*1000,2),'reused':reused,'result_count':len(result) if isinstance(result,list) else None,'error':error}
        self.trace.append(event);self.progress(event,self.cache)
        # Do not send user-supplied cell text to the model in tool responses.
        if status=='completed' and isinstance(result,list):return {'count':len(result),'findings':[{'id':e['id'],'type':e['type'],'severity':e['severity'],'action':e['action']} for e in result[:100]]}
        return result

def run(rows,c,provider=None,progress=lambda t,c:None,cached=None,provider_error=None):
    d=Dispatcher(rows,c,progress,cached); errors=[]; turns=0
    # Give the model real tool calls, with empty arguments bound to the current run.
    if provider:
        contents=[{'role':'user','parts':[{'text':json.dumps({'task':'Call the available tools to inspect this operations workflow. Call all required checks before summarise_exceptions. You may call multiple tools in one turn. Do not invent results.','scope':c.workflow,'rules':c.rules,'required_tools':d.names})}]}]
        for _ in range(3):
            missing=[k for k in d.names if k not in d.cache]
            if not missing:break
            # Aggregation is exposed only after all checks have run.
            allowed=[k for k in missing if k!='summarise_exceptions'] or ['summarise_exceptions']
            declarations=[{'name':k,'description':DESCRIPTIONS[k]} for k in allowed]
            try:content=provider.function_turn(contents,declarations);turns+=1
            except ProviderError as e:errors.append(str(e));break
            parts=[];called=False
            for p in content.get('parts',[]):
                if 'functionCall' not in p:continue
                fc=p['functionCall'];name=fc.get('name','');args=fc.get('args',{});called=True
                if name not in allowed:
                    result=d.call('__out_of_scope__',args,'model')
                else:result=d.call(name,args,'model')
                response={'name':name,'response':{'result':result}}
                if fc.get('id'):response['id']=fc['id']
                parts.append({'functionResponse':response})
            if not called:errors.append('Model returned no tool call.');break
            contents.extend([content,{'role':'user','parts':parts}])
    elif provider_error:errors.append(provider_error)
    # Enforce complete checks even if model omits them. Never describe these as model calls.
    for k in d.names:
        if k not in d.cache:d.call(k,{},'controller')
    incomplete=[k for k in d.names if k not in d.cache]
    ex=d.exceptions();m=d.cache.get('summarise_exceptions');note=None;live_note=False
    if not incomplete and provider:
        ordered=sorted(ex,key=lambda e:({'Critical':0,'High':1,'Medium':2,'Low':3}[e['severity']],e['row']))
        payload={'metrics':m,'findings':[{'id':e['id'],'type':e['type'],'severity':e['severity'],'action':e['action']} for e in ordered[:100]],'total_findings':len(ex)}
        for _ in range(2):
            try:
                raw=provider.generate('Return JSON with summary (qualitative, no digits, number words, quantitative claims or unverified commitments), priority_ids (up to five supplied IDs), actions (up to five exact distinct supplied action strings). Use only tool findings. Write two or three concise sentences naming the most urgent detected exception types, then specific review priorities for other detected categories. Distinguish recommendations from completed actions. Avoid generic statements that merely say exceptions exist, unsupported consequences, and claims that all findings are resolved. Prioritise critical findings in priority_ids, then high severity. Never claim actions have happened. If no findings, describe that narrowly for checked scope.',payload)
                note=validate_note(raw,ex);live_note=True;break
            except (ProviderError,ValueError,ValidationError) as e:errors.append(str(e) if isinstance(e,ProviderError) else 'Generated note failed structural validation.')
    if note is None and not incomplete:
        ordered=sorted(ex,key=lambda e:({'Critical':0,'High':1,'Medium':2,'Low':3}[e['severity']],e['row']))
        note={'summary':'Operational exceptions require review against the imported records.' if ex else 'No exceptions were detected within the selected workflow scope.','priority_ids':[e['id'] for e in ordered[:5]],'actions':list(dict.fromkeys(e['action'] for e in ordered))[:5]}
    model_success=sum(t['origin']=='model' and t['status']=='completed' and not t['reused'] for t in d.trace)
    # note mode determined independently of whether the controller had to complete checks.
    return {'exceptions':ex,'metrics':m,'trace':d.trace,'cache':d.cache,'errors':errors,'incomplete':incomplete,'note':note,'note_mode':'ai' if live_note else 'local' if note else 'unavailable','model_calls':model_success,'model_turns':turns,'status':'incomplete' if incomplete else 'ready','config':c.model_dump(mode='json')}

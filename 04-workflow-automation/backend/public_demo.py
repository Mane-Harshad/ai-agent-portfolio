"""Restricted public service. No database writes, external AI or user file ingestion."""
import json, secrets, time, threading
from collections import deque
from copy import deepcopy
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from .core import Config
from .agent import run, validate_note
from .store import now, new_run

ROOT=Path(__file__).resolve().parents[1]
SNAPSHOT=json.loads((ROOT/'deployment/snapshot.json').read_text(encoding='utf-8'))
ROWS=[{k:v for k,v in r.items() if k!='valid'} for r in SNAPSHOT['rows']]
RECORDED=SNAPSHOT['runs'][0]['id']
LOCK=threading.RLock()
SESSIONS={}
GLOBAL=deque()
TTL=1200
MAX_SESSIONS=24
MAX_RUNS=3
MAX_BODY=8192
app=FastAPI(title='Workflow Intelligence public demo',docs_url=None,redoc_url=None,openapi_url=None)

class LimitBody:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        async def no_cache(msg):
            if msg['type']=='http.response.start':
                msg['headers']=[(k,v) for k,v in msg.get('headers',[]) if k.lower()!=b'cache-control']+[(b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff')]
            await send(msg)
        if scope['method']=='POST':
            chunks=[];size=0
            while True:
                msg=await receive()
                if msg['type']=='http.disconnect':return
                data=msg.get('body',b'');size+=len(data)
                if size>MAX_BODY:return await JSONResponse({'detail':'Request exceeds public demo limit.'},413)(scope,receive,no_cache)
                chunks.append(data)
                if not msg.get('more_body'):break
            body=b''.join(chunks); sent=False
            async def replay():
                nonlocal sent
                if not sent:sent=True;return {'type':'http.request','body':body,'more_body':False}
                return await receive()
            return await self.app(scope,replay,no_cache)
        return await self.app(scope,receive,no_cache)
app.add_middleware(LimitBody)

def error(status,text):raise HTTPException(status,text)
def prune(t):
    for token,s in list(SESSIONS.items()):
        if t-s['last']>TTL:del SESSIONS[token]
def budget(queue,limit,t):
    while queue and t-queue[0]>=60:queue.popleft()
    if len(queue)>=limit:error(429,'Public demo is busy. Please retry later.')
    queue.append(t)
def session(token,write=False):
    t=time.monotonic();prune(t);s=SESSIONS.get(token or '')
    if not s:error(401,'Your temporary demo session expired. Start a new workflow.')
    if write:budget(GLOBAL,90,t);budget(s['requests'],25,t)
    s['last']=t
    return s
def public(r):return deepcopy({k:v for k,v in r.items() if k not in ('rows','cache')})
def find(s,id,revision=None):
    r=next((r for r in s['runs'] if r['id']==id),None)
    if not r:error(404,'Run not found in this demo session.')
    if revision is not None and r['revision']!=revision:error(409,'Results changed. Refresh and retry.')
    if r['status']!='ready':error(409,'Complete the workflow first.')
    return r
def changed(r,action,**kw):
    r['revision']+=1;r['approved']=False;r['history'].append({'action':action,'time':now(),'revision':r['revision'],**kw});return public(r)

class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class RunRequest(Strict):
    config:Config
    confirm:bool=False
    live:bool=False
class Edit(Strict):
    revision:int
    summary:str=Field(max_length=450)
class Change(Strict):
    revision:int
    status:str
    reason:str=Field('',max_length=500)
class Approval(Strict):
    revision:int
    confirm:bool=False

@app.get('/api/health')
def health():return {'status':'ready','mode':'public-demo','ai_enabled':False}
@app.post('/api/session')
def create_session():
    with LOCK:
        t=time.monotonic();prune(t);budget(GLOBAL,90,t)
        if len(SESSIONS)>=MAX_SESSIONS:error(503,'All temporary demo sessions are busy. Explore the recorded results and retry later.')
        token=secrets.token_urlsafe(32);SESSIONS[token]={'last':t,'last_run':-100.0,'runs':[],'requests':deque()};return {'token':token}
@app.get('/api/state')
def state(x_demo_session:str|None=Header(None)):
    with LOCK:
        s=session(x_demo_session);return {**SNAPSHOT,'runs':[public(r) for r in s['runs']]+SNAPSHOT['runs']}
@app.post('/api/run')
def execute(req:RunRequest,x_demo_session:str|None=Header(None)):
    if req.live:error(403,'Live Gemini requests are disabled in the public demo.')
    try:c=req.config.checked()
    except ValueError as e:error(400,str(e))
    if not 2000<=c.reporting_date.year<=2100:error(400,'Choose a reporting year between 2000 and 2100.')
    with LOCK:
        s=session(x_demo_session,True);t=time.monotonic()
        if t-s['last_run']<5:error(429,'Please allow five seconds between runs.')
        if len(s['runs'])>=MAX_RUNS:error(429,'This demo session allows three workflow runs. Reload to return to the recorded example.')
        s['last_run']=t
        r=new_run({**SNAPSHOT['dataset'],'rows':deepcopy(ROWS)},c)
        r.update(run(r['rows'],c,provider=None));r.update(finished=now(),requested_live=False,demo_session=True)
        s['runs'].insert(0,r);return public(r)
@app.post('/api/run/{id}/exception/{eid}')
def disposition(id:str,eid:str,req:Change,x_demo_session:str|None=Header(None)):
    with LOCK:
        r=find(session(x_demo_session,True),id,req.revision)
        e=next((e for e in r['exceptions'] if e['id']==eid),None)
        if e is None:error(404,'Exception not found.')
        if req.status not in ('Open','Acknowledged','Resolved','Dismissed'):error(400,'Invalid review status.')
        if req.status in ('Resolved','Dismissed') and not req.reason.strip():error(400,'Provide a review reason.')
        if len(r['history'])>=30:error(429,'Review history limit reached.')
        prev=e['status'];e.update(status=req.status,reason=req.reason.strip());e['history'].append({'from':prev,'to':req.status,'reason':e['reason'],'time':now()})
        return changed(r,'Demo finding reviewed',exception=eid,status=req.status,reason=e['reason'])
@app.post('/api/run/{id}/note')
def edit(id:str,req:Edit,x_demo_session:str|None=Header(None)):
    with LOCK:
        r=find(session(x_demo_session,True),id,req.revision)
        if len(r['history'])>=30:error(429,'Review history limit reached.')
        try:r['note']=validate_note({**r['note'],'summary':req.summary.strip()},r['exceptions'])
        except ValueError:error(400,'Use a qualitative status note of at least ten characters, without figures.')
        r['note_edited']=True;return changed(r,'Demo status note edited')
@app.post('/api/run/{id}/approve')
def approve(id:str,req:Approval,x_demo_session:str|None=Header(None)):
    with LOCK:
        r=find(session(x_demo_session,True),id,req.revision)
        if not req.confirm:error(400,'Confirm your demonstration review.')
        if len(r['history'])>=30:error(429,'Review history limit reached.')
        if r.get('incomplete') or not r.get('metrics'):error(400,'Incomplete findings cannot be approved.')
        try:validate_note(r['note'],r['exceptions'])
        except ValueError:error(400,'Invalid status note.')
        r.update(approved=True,approved_revision=r['revision'],approved_at=now());r['history'].append({'action':'Demo report approved','revision':r['revision'],'time':r['approved_at']});return public(r)
@app.get('/api/run/{id}/export/{fmt}')
def download(id:str,fmt:str,x_demo_session:str|None=Header(None)):
    with LOCK:
        s=session(x_demo_session,True);r=deepcopy(find(s,id))
        if not r.get('approved') or r.get('approved_revision')!=r['revision']:error(400,'Review and approve this demo report before export.')
        # Session reports are deliberately not exported in the public pilot; the original
        # approved sample reports are served as immutable static files by the frontend.
        error(403,'Only the recorded approved sample report is downloadable in the public demo.')

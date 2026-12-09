"""Public workflow service with temporary isolated data, bounded jobs and approved exports."""
import json, secrets, time, threading, os, io, zipfile, asyncio
from collections import deque
from copy import deepcopy
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from .core import Config, FIELDS, read_sheet, validate, digest
from .agent import run, validate_note
from .store import now, new_run
from .llm import Gemini, ProviderError
from . import export

ROOT=Path(__file__).resolve().parents[1]
SNAPSHOT=json.loads((ROOT/'deployment/snapshot.json').read_text(encoding='utf-8'))
ROWS=[{k:v for k,v in r.items() if k!='valid'} for r in SNAPSHOT['rows']]
RECORDED=SNAPSHOT['runs'][0]['id']
LOCK=threading.RLock()
SESSIONS={}
GLOBAL=deque()
TTL=1200
MAX_SESSIONS=12
MAX_RUNS=10
MAX_LIVE=3
MAX_ROWS=500
MAX_UPLOAD=2_000_000
MAX_BODY=8192
MAX_SESSION_BYTES=2_500_000
MAX_SESSION_ROWS=1500
ACTIVE_JOBS=set()
LIVE_JOBS=set()
LIVE_STARTS=deque()
UPLOAD_SLOTS=threading.BoundedSemaphore(2)
BODY_SLOTS=threading.BoundedSemaphore(3)
EXPORT_SLOTS=threading.BoundedSemaphore(2)

def ai_enabled():
    return os.getenv('PUBLIC_DEMO_AI_ENABLED','').lower() in ('1','true') and bool(os.getenv('GEMINI_API_KEY','').strip())

def sample_dataset():
    return {**deepcopy(SNAPSHOT['dataset']),'rows':deepcopy(ROWS)}

def size_of(value):
    return len(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8'))

def checked_records(rows,row=None):
    _,errors=validate(rows);bad={e['row'] for e in errors}
    data=[{**x,'valid':x['row'] not in bad} for x in rows if row is None or x['row']==row]
    if row is not None and not data:error(404,'Source record not found.')
    return {'rows':data,'validation':[e for e in errors if row is None or e['row']==row]}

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
            upload=scope['path']=='/api/import'
            if upload:
                headers=dict(scope.get('headers',[]));token=headers.get(b'x-demo-session',b'').decode('ascii','ignore')
                with LOCK:
                    prune(time.monotonic());allowed=token in SESSIONS
                if not allowed:return await JSONResponse({'detail':'Start or reconnect your temporary session first.'},401)(scope,receive,no_cache)
            if upload and not BODY_SLOTS.acquire(blocking=False):return await JSONResponse({'detail':'Upload service is busy. Try again shortly.'},429)(scope,receive,no_cache)
            try:
                return await self.buffer(scope,receive,no_cache,MAX_UPLOAD+32_768 if upload else MAX_BODY)
            finally:
                if upload:BODY_SLOTS.release()
        return await self.app(scope,receive,no_cache)
    async def buffer(self,scope,receive,no_cache,limit):
            chunks=[];size=0;deadline=time.monotonic()+30
            while True:
                try:msg=await asyncio.wait_for(receive(),timeout=max(.01,deadline-time.monotonic()))
                except asyncio.TimeoutError:return await JSONResponse({'detail':'Upload or request timed out.'},408)(scope,receive,no_cache)
                if msg['type']=='http.disconnect':return
                data=msg.get('body',b'');size+=len(data)
                if size>limit:return await JSONResponse({'detail':'Request exceeds public demo limit.'},413)(scope,receive,no_cache)
                chunks.append(data)
                if not msg.get('more_body'):break
            body=b''.join(chunks); sent=False
            async def replay():
                nonlocal sent
                if not sent:sent=True;return {'type':'http.request','body':body,'more_body':False}
                return await receive()
            return await self.app(scope,replay,no_cache)
app.add_middleware(LimitBody)

def error(status,text):raise HTTPException(status,text)
def prune(t):
    for token,s in list(SESSIONS.items()):
        if token not in ACTIVE_JOBS and t-s['last']>TTL:del SESSIONS[token]
def budget(queue,limit,t):
    while queue and t-queue[0]>=60:queue.popleft()
    if len(queue)>=limit:error(429,'Public demo is busy. Please retry later.')
    queue.append(t)
def session(token,write=False):
    t=time.monotonic();prune(t);s=SESSIONS.get(token or '')
    if not s:error(401,'Your temporary demo session expired. Start a new workflow.')
    if write:budget(GLOBAL,90,t);budget(s['requests'],25,t)
    else:budget(s['reads'],90,t)
    s['last']=t
    return s
def public(r):return deepcopy({k:v for k,v in r.items() if k not in ('rows','cache')})
def idle(token):
    if token in ACTIVE_JOBS:error(409,'A workflow is running. Wait for completion.')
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
def health():return {'status':'ready','mode':'public-demo','ai_enabled':ai_enabled(),'api_version':2}
@app.post('/api/session')
def create_session():
    with LOCK:
        t=time.monotonic();prune(t);budget(GLOBAL,90,t)
        if len(SESSIONS)>=MAX_SESSIONS:error(503,'All temporary demo sessions are busy. Explore the recorded results and retry later.')
        token=secrets.token_urlsafe(32);SESSIONS[token]={'last':t,'last_run':-100.0,'runs':[],'requests':deque(),'reads':deque(),'dataset':sample_dataset(),'live_count':0};return {'token':token}
@app.get('/api/state')
def state(x_demo_session:str|None=Header(None)):
    with LOCK:
        s=session(x_demo_session);d=s['dataset'];return {**SNAPSHOT,'dataset':{k:v for k,v in d.items() if k not in ('rows','preview')},**checked_records(d['rows']),'runs':[public(r) for r in s['runs']]+SNAPSHOT['runs']}
@app.get('/api/run/{id}/records')
def records(id:str,row:int|None=None,x_demo_session:str|None=Header(None)):
    if id==RECORDED:return checked_records(ROWS,row)
    with LOCK:
        r=find(session(x_demo_session),id);return checked_records(r['rows'],row)

@app.post('/api/import')
def upload(file:UploadFile=File(...),sheet:str=Form(''),mapping:str=Form('{}'),commit:bool=Form(False),confirmed:bool=Form(False),x_demo_session:str|None=Header(None)):
    with LOCK:
        session(x_demo_session,True);idle(x_demo_session)
    if not UPLOAD_SLOTS.acquire(blocking=False):error(429,'Spreadsheet processing is busy. Try again shortly.')
    try:
        raw=file.file.read(MAX_UPLOAD+1)
        if len(raw)>MAX_UPLOAD:error(413,'Maximum public upload size is 2 MB.')
        filename=(file.filename or '').replace('\\','/').split('/')[-1]
        if not filename or len(filename)>160 or any(ord(c)<32 for c in filename):error(400,'Choose a valid spreadsheet filename.')
        if len(sheet)>128 or len(mapping)>8192:error(400,'Worksheet or mapping exceeds the supported length.')
        try:
            mp=json.loads(mapping)
            if not isinstance(mp,dict) or not set(mp)<=set(FIELDS) or any(not isinstance(v,str) or len(v)>200 for v in mp.values()):raise ValueError('Invalid column mapping.')
            if filename.lower().endswith('.xlsx'):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    items=z.infolist()
                    if len(items)>200 or sum(i.file_size for i in items)>8_000_000:raise ValueError('Workbook expands beyond the public limit of 8 MB.')
                    if any(i.flag_bits & 1 for i in items):raise ValueError('Encrypted workbooks are not supported.')
                    # Block XML declarations that can expand entities; never execute macros or formulas.
                    for i in items:
                        if i.filename.lower().endswith(('.xml','.rels')):
                            xml=z.read(i).replace(b'\x00',b'').upper()
                            if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:raise ValueError('Workbook XML declarations are not supported.')
            d=read_sheet(raw,filename,sheet or None,mp,max_rows=MAX_ROWS,max_columns=40,max_expanded=8_000_000)
            if len(d['sheets'])>10:raise ValueError('Maximum ten worksheets per workbook.')
            vals=[str(v) for r in d['rows'] for k,v in r.items() if k!='row']+[str(v) for r in d['preview'] for v in r]+d['headers']+d['sheets']
            if any(len(v)>200 or any(ord(c)<32 and c not in '\t\n\r' for c in v) for v in vals):raise ValueError('Public spreadsheet cells and headings must contain at most 200 characters and no unsupported control characters.')
            if sum(map(len,vals))>160_000:raise ValueError('Spreadsheet text exceeds the public processing limit.')
            if commit:
                if d['missing']:raise ValueError('Map all required columns first.')
                if not confirmed:raise ValueError('Confirm that the data is permitted and contains no personal or confidential information.')
                d.update(synthetic=False,confirmed=True,fingerprint=digest(d['rows']))
                with LOCK:
                    s=session(x_demo_session);idle(x_demo_session)
                    if size_of(d)+sum(size_of(r) for r in s['runs'])>MAX_SESSION_BYTES:raise ValueError('Session storage limit reached. Start a fresh session to import more records.')
                    s['dataset']=d
            return {k:v for k,v in d.items() if k!='rows'}|{'count':len(d['rows'])}
        except (ValueError,TypeError,zipfile.BadZipFile) as e:error(400,str(e))
    finally:UPLOAD_SLOTS.release();file.file.close()

def complete(token,r,c,live):
    try:
        provider=None;err=None
        if live:
            try:provider=Gemini()
            except ProviderError as e:err=str(e)
        result=run(r['rows'],c,provider=provider,provider_error=err)
        result.pop('cache',None)
        with LOCK:
            s=SESSIONS[token]
            candidate={**r,**result,'finished':now()}
            if size_of(candidate)+size_of(s['dataset'])+sum(size_of(x) for x in s['runs'] if x is not r)>MAX_SESSION_BYTES:
                r.update(status='incomplete',errors=['Result exceeds temporary session storage limit. Use a smaller spreadsheet or start a fresh session.'],finished=now())
            else:r.update(candidate)
    except Exception:
        with LOCK:r.update(status='incomplete',errors=['Workflow execution failed. Start a new run.'],finished=now())
    finally:
        with LOCK:
            ACTIVE_JOBS.discard(token);LIVE_JOBS.discard(token)
            if token in SESSIONS:SESSIONS[token]['last']=time.monotonic()

@app.post('/api/run')
def execute(req:RunRequest,x_demo_session:str|None=Header(None)):
    try:c=req.config.checked()
    except ValueError as e:error(400,str(e))
    if not 2000<=c.reporting_date.year<=2100:error(400,'Choose a reporting year between 2000 and 2100.')
    with LOCK:
        s=session(x_demo_session,True);idle(x_demo_session);t=time.monotonic()
        if req.live and not ai_enabled():error(403,'AI-assisted execution is not configured. Deterministic checks remain available.')
        if req.live and not req.confirm:error(400,'Confirm permitted non-confidential data before using AI.')
        if t-s['last_run']<5:error(429,'Please allow five seconds between runs.')
        if len(s['runs'])>=MAX_RUNS:error(429,'This session allows ten total workflow runs. Reload to start a new session.')
        if sum(len(r['rows']) for r in s['runs'])+len(s['dataset']['rows'])>MAX_SESSION_ROWS:error(429,'Session record history limit reached. Reload to start a new session.')
        if size_of(s['dataset'])*2+sum(size_of(r) for r in s['runs'])>MAX_SESSION_BYTES:error(429,'Session storage limit reached. Reload to start a fresh session.')
        if len(ACTIVE_JOBS)>=2:error(429,'Workflow processing is busy. Try again shortly.')
        if req.live:
            while LIVE_STARTS and t-LIVE_STARTS[0]>=86400:LIVE_STARTS.popleft()
            if s['live_count']>=MAX_LIVE or len(LIVE_STARTS)>=6 or sum(t-x<3600 for x in LIVE_STARTS)>=3:error(429,'Public AI usage limit reached. Choose deterministic execution or try later.')
            if LIVE_JOBS:error(429,'An AI workflow is already running. Try again shortly.')
            s['live_count']+=1;LIVE_STARTS.append(t);LIVE_JOBS.add(x_demo_session)
        s['last_run']=t
        r=new_run(deepcopy(s['dataset']),c);r.update(requested_live=req.live,demo_session=True);s['runs'].insert(0,r);ACTIVE_JOBS.add(x_demo_session)
    if req.live:
        try:threading.Thread(target=complete,args=(x_demo_session,r,c,True),daemon=True).start()
        except RuntimeError:
            with LOCK:ACTIVE_JOBS.discard(x_demo_session);LIVE_JOBS.discard(x_demo_session);r.update(status='incomplete',errors=['Could not start workflow. Try again.'])
    else:complete(x_demo_session,r,c,False)
    with LOCK:return public(r)
@app.post('/api/run/{id}/exception/{eid}')
def disposition(id:str,eid:str,req:Change,x_demo_session:str|None=Header(None)):
    with LOCK:
        idle(x_demo_session);r=find(session(x_demo_session,True),id,req.revision)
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
        idle(x_demo_session);r=find(session(x_demo_session,True),id,req.revision)
        if len(r['history'])>=30:error(429,'Review history limit reached.')
        try:r['note']=validate_note({**r['note'],'summary':req.summary.strip()},r['exceptions'])
        except ValueError:error(400,'Use a qualitative status note of at least ten characters, without figures.')
        r['note_edited']=True;return changed(r,'Demo status note edited')
@app.post('/api/run/{id}/approve')
def approve(id:str,req:Approval,x_demo_session:str|None=Header(None)):
    with LOCK:
        idle(x_demo_session);r=find(session(x_demo_session,True),id,req.revision)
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
    if fmt not in ('pdf','xlsx','md'):error(400,'Unsupported report format.')
    if not EXPORT_SLOTS.acquire(blocking=False):error(429,'Report generation is busy. Try again shortly.')
    try:
        fn,media={'pdf':(export.pdf,'application/pdf'),'xlsx':(export.xlsx,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),'md':(export.markdown,'text/markdown; charset=utf-8')}[fmt]
        body=fn(r)
        return Response(body,media_type=media,headers={'Content-Disposition':f'attachment; filename="operations-{id}.{fmt}"'})
    except Exception:error(422,'Unable to generate this report. Review the input values and try again.')
    finally:EXPORT_SLOTS.release()

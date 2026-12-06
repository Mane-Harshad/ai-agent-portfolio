import json,threading,os,uuid
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI,UploadFile,File,Form,HTTPException,Request
from fastapi.responses import FileResponse,Response,JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
from . import store,export
from .core import Config,read_sheet,digest,validate,FIELDS,RULES
from .agent import run,validate_note
from .llm import Gemini,ProviderError

@asynccontextmanager
async def lifespan(app):store.init();yield
app=FastAPI(title='Workflow Intelligence',lifespan=lifespan)
ROOT=store.ROOT
JOBS=set()
@app.middleware('http')
async def local_only(request:Request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin');host=request.headers.get('host','')
        if origin and origin not in ('http://'+host,'https://'+host):return JSONResponse({'detail':'Cross-origin write blocked.'},403)
    return await call_next(request)

def fail(e):raise HTTPException(400,str(e))
def busy():
    if JOBS:raise HTTPException(409,'A workflow is running. Wait for it to finish.')

def public_run(r):return {k:v for k,v in r.items() if k not in ('rows','cache')}
@app.get('/api/state')
def state():
    d=store.get('dataset');valid,errors=validate(d['rows']);bad={e['row'] for e in errors}
    return {'dataset':{k:v for k,v in d.items() if k not in ('rows','preview')},'rows':[{**r,'valid':r['row'] not in bad} for r in d['rows']],'validation':errors,'runs':[public_run(r) for r in store.get('runs') or []],'fields':FIELDS,'rules':RULES}
@app.get('/api/run/{id}/records')
def run_records(id:str,row:int|None=None):
    try:r=store.find_run(id)
    except ValueError as e:fail(e)
    _,errors=validate(r['rows']);bad={e['row'] for e in errors}
    rows=[{**x,'valid':x['row'] not in bad} for x in r['rows'] if row is None or x['row']==row]
    if row is not None and not rows:raise HTTPException(404,'Source record not found.')
    return {'rows':rows,'validation':[e for e in errors if row is None or e['row']==row]}
@app.get('/api/template')
def template():return FileResponse(ROOT/'data/inventory_template.xlsx',filename='inventory_template.xlsx')
@app.get('/api/sample')
def sample():return FileResponse(ROOT/'data/inventory_operations.xlsx',filename='inventory_operations.xlsx')
@app.post('/api/import')
async def upload(file:UploadFile=File(...),sheet:str=Form(''),mapping:str=Form('{}'),commit:bool=Form(False),confirmed:bool=Form(False)):
    try:
        raw=await file.read(5_000_001);mp=json.loads(mapping)
        if not isinstance(mp,dict):raise ValueError('Invalid column mapping.')
        d=read_sheet(raw,file.filename or '',sheet or None,mp)
        if commit:
            if d['missing']:raise ValueError('Map all required columns first.')
            if not confirmed:raise ValueError('Confirm that the data is permitted and contains no personal or confidential information.')
            with store.LOCK:
                busy();d['synthetic']=False;d['confirmed']=True;d['fingerprint']=digest(d['rows']);store.put('dataset',d)
        return {k:v for k,v in d.items() if k!='rows'}|{'count':len(d['rows'])}
    except (ValueError,TypeError) as e:fail(e)

class RunRequest(BaseModel):
    config:Config
    confirm:bool=False
    live:bool=True

def execute(r,live):
    try:
        provider=None;err=None
        if live:
            try:provider=Gemini()
            except ProviderError as e:err=str(e)
        def progress(event,cache):
            r['trace'].append(event);r['cache']=cache.copy();store.save_run(r)
        result=run(r['rows'],Config.model_validate(r['config']).checked(),provider,progress,cached=r.get('cache'),provider_error=err)
        result['trace']=r['trace'];r.update(result);r['finished']=store.now();r['requested_live']=live;store.save_run(r)
    except Exception:
        r['status']='incomplete';r['errors']=['Unexpected execution failure. Retry to resume completed checks.'];store.save_run(r)
    finally:
        with store.LOCK:JOBS.discard(r['id'])

def launch(r,live):
    JOBS.add(r['id']);store.save_run(r);threading.Thread(target=execute,args=(r,live),daemon=True).start();return public_run(r)
@app.post('/api/run')
def start(req:RunRequest):
    try:
        c=req.config.checked()
        if req.live and not req.confirm:raise ValueError('Confirm public or permitted non-confidential data before using AI.')
        with store.LOCK:
            busy();d=store.get('dataset');r=store.new_run(d,c);return launch(r,req.live)
    except ValueError as e:fail(e)
@app.post('/api/run/{id}/retry')
def retry(id:str,req:RunRequest):
    with store.LOCK:
        busy();r=store.find_run(id)
        if r['status'] not in ('incomplete','interrupted') and not (r['status']=='ready' and r.get('note_mode')=='local' and not r.get('approved')):fail(ValueError('Only incomplete or unapproved local-fallback runs can be retried.'))
        if req.live and not req.confirm:fail(ValueError('Confirm permitted data before using AI.'))
        # Keep saved input/config; reset approval and note, preserve prior findings for incomplete runs only.
        if r['status']=='ready':r['cache']={}
        r.update(status='running',approved=False,revision=r['revision']+1);return launch(r,req.live)
class Change(BaseModel):
    revision:int
    status:str
    reason:str=Field('',max_length=500)
class Edit(BaseModel):
    revision:int
    summary:str=Field(max_length=450)
class Approval(BaseModel):
    revision:int
    confirm:bool=False

def editable(id,rev):
    busy();r=store.find_run(id)
    if r['status']!='ready':fail(ValueError('Complete the workflow first.'))
    if rev!=r['revision']:raise HTTPException(409,'Results changed. Refresh and try again.')
    return r

def changed(r,action,**kw):
    r['revision']+=1;r['approved']=False;r['history'].append({'action':action,'time':store.now(),'revision':r['revision'],**kw});store.save_run(r);return public_run(r)
@app.post('/api/run/{id}/exception/{eid}')
def disposition(id:str,eid:str,req:Change):
    with store.LOCK:
        r=editable(id,req.revision);e=next((e for e in r['exceptions'] if e['id']==eid),None)
        if not e:raise HTTPException(404,'Exception not found.')
        if req.status not in ('Open','Acknowledged','Resolved','Dismissed'):fail(ValueError('Invalid disposition.'))
        if req.status in ('Resolved','Dismissed') and not req.reason.strip():fail(ValueError('Provide a reason for resolution or dismissal.'))
        prev=e['status'];e.update(status=req.status,reason=req.reason.strip());e['history'].append({'from':prev,'to':req.status,'reason':e['reason'],'time':store.now()});return changed(r,'Exception reviewed',exception=eid,status=req.status,reason=e['reason'])
@app.post('/api/run/{id}/note')
def note(id:str,req:Edit):
    with store.LOCK:
        r=editable(id,req.revision)
        try:r['note']=validate_note({**r['note'],'summary':req.summary.strip()},r['exceptions'])
        except ValueError as e:fail(e)
        r['note_edited']=True;return changed(r,'Status note edited')
@app.post('/api/run/{id}/approve')
def approve(id:str,req:Approval):
    with store.LOCK:
        r=editable(id,req.revision)
        if not req.confirm:fail(ValueError('Confirm that you reviewed the findings and status note.'))
        if r.get('incomplete') or not r.get('metrics'):fail(ValueError('Incomplete findings cannot be approved.'))
        try:validate_note(r['note'],r['exceptions'])
        except ValueError as e:fail(e)
        r.update(approved=True,approved_revision=r['revision'],approved_at=store.now());r['history'].append({'action':'Report approved','revision':r['revision'],'time':r['approved_at']});store.save_run(r);return public_run(r)
@app.get('/api/run/{id}/export/{fmt}')
def download(id:str,fmt:str):
    try:
        r=store.find_run(id)
        if fmt not in ('pdf','xlsx','md'):raise ValueError('Unsupported export format.')
        body,media={'pdf':(export.pdf,'application/pdf'),'xlsx':(export.xlsx,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),'md':(export.markdown,'text/markdown; charset=utf-8')}[fmt];return Response(body(r),media_type=media,headers={'Content-Disposition':f'attachment; filename="operations-{id}.{fmt}"'})
    except ValueError as e:fail(e)
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')

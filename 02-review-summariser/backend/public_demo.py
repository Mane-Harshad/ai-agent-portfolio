"""Public review API: private in-memory sessions and bounded asynchronous AI jobs."""
import copy,csv,io,json,os,secrets,threading,time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from fastapi import FastAPI,HTTPException,Request,Body,UploadFile,File
from fastapi.responses import JSONResponse,Response
from pydantic import BaseModel,Field
from .analyser import aggregate,classify,drafts,insights,validate_draft
from .preprocessing import parse_csv,fingerprint
from .llm import Gemini,ProviderError
ROOT=Path(__file__).resolve().parents[1]
SAMPLE=json.loads((ROOT/'deployment/sample.json').read_text(encoding='utf-8'))
app=FastAPI(title='Review Intelligence Public API',docs_url=None,redoc_url=None,openapi_url=None)
LOCK=threading.RLock(); SESSIONS={}; TTL=1200; LIMIT=12; AI_HOUR=12; AI_DAY=24; HISTORY=deque(); POOL=ThreadPoolExecutor(max_workers=1); ACTIVE=False; PROVIDER=None

def enabled():return os.getenv('PUBLIC_DEMO_AI_ENABLED','').lower()=='true' and bool(os.getenv('GEMINI_API_KEY','').strip())
def fail(code,msg):raise HTTPException(code,msg)
class BodyLimit:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method'] not in ('POST','PUT','PATCH'):return await self.app(scope,receive,send)
        data=bytearray()
        while True:
            m=await receive()
            if m['type']=='http.disconnect':return
            data.extend(m.get('body',b''))
            if len(data)>550_000:return await JSONResponse({'detail':'Request exceeds public size limit.'},413)(scope,receive,send)
            if not m.get('more_body'):break
        sent=False
        async def replay():
            nonlocal sent
            if sent:return await receive()
            sent=True;return {'type':'http.request','body':bytes(data),'more_body':False}
        return await self.app(scope,replay,send)
app.add_middleware(BodyLimit)
@app.middleware('http')
async def cache(req,call_next):
    r=await call_next(req);r.headers['Cache-Control']='no-store';r.headers['X-Content-Type-Options']='nosniff';return r

def purge():
    now=time.monotonic()
    for k,s in list(SESSIONS.items()):
        if now-s['seen']>TTL and not s['busy']:del SESSIONS[k]
def session(req):
    purge();s=SESSIONS.get(req.headers.get('x-demo-session',''))
    if not s:fail(401,'Session expired. Reload to begin a new temporary collection.')
    s['seen']=time.monotonic();return s
def writable(s):
    if s['busy']:fail(409,'Wait for the current analysis batch to complete.')
    if s['writes']>=100:fail(429,'Session operation limit reached.')
    s['writes']+=1
def snapshot(s):
    r=s['rows'];return copy.deepcopy({'reviews':r,'metrics':aggregate(r),'insights':s['insights'],'privacy_confirmed':s['privacy'],'fingerprint':fingerprint(r),'property':r[0]['property'] if r else None})
def event(s,r,action):
    s['history'].setdefault(r['id'],[]).append({'action':action,'revision':r['revision'],'at':datetime.now(timezone.utc).isoformat(timespec='seconds')})
def find(s,rid):
    r=next((r for r in s['rows'] if r['id']==rid),None)
    if r is None:fail(404,'Review not found.')
    return r
def replace(s,rs):
    s.update(rows=[dict(r,analysis=None,draft=None,status='not drafted',revision=0) for r in rs],insights=None,privacy=False,history={})
@app.get('/api/health')
def health():return {'status':'ready','mode':'public-demo','ai_enabled':enabled(),'api_version':1}
@app.post('/api/session')
def start():
    with LOCK:
        purge()
        if len(SESSIONS)>=LIMIT:fail(503,'Demo capacity reached. Explore the example or try again later.')
        token=secrets.token_urlsafe(32);SESSIONS[token]={'rows':copy.deepcopy(SAMPLE['reviews']),'insights':copy.deepcopy(SAMPLE['insights']),'privacy':False,'seen':time.monotonic(),'busy':False,'writes':0,'ai':0,'history':{},'jobs':{}};return {'token':token}
@app.get('/api/state')
def state(req:Request):
    with LOCK:return snapshot(session(req))
@app.post('/api/import')
def upload(req:Request,file:UploadFile=File(...)):
    with LOCK:
        s=session(req);writable(s)
        if not (file.filename or '').lower().endswith('.csv'):fail(400,'Use a UTF-8 CSV file.')
        data=file.file.read(500_001)
        if len(data)>500_000:fail(413,'Maximum CSV size is 500 KB.')
        try:rs=parse_csv(data)
        except (ValueError,csv.Error,TypeError):fail(400,'Invalid CSV. Check the template, ratings and required columns.')
        if len(rs)>100 or any(len(r['review_text'])>1500 for r in rs):fail(400,'Maximum 100 unique reviews, 1,500 characters per review.')
        replace(s,rs);return snapshot(s)
@app.post('/api/reset-sample')
def reset_sample(req:Request):
    with LOCK:
        s=session(req);writable(s);replace(s,SAMPLE['reviews']);return snapshot(s)
@app.post('/api/privacy')
def privacy(req:Request,confirmed:bool=Body(embed=True)):
    with LOCK:
        s=session(req);writable(s);s['privacy']=confirmed;return snapshot(s)
class Edit(BaseModel):
    draft:str=Field(min_length=1,max_length=1600);revision:int=Field(ge=0)
class Decision(BaseModel):
    action:str;revision:int=Field(ge=0)
def checked(s,rid,revision):
    r=find(s,rid)
    if r['revision']!=revision:fail(409,'Response changed. Refresh and try again.')
    if not r['draft']:fail(409,'Generate a draft first.')
    return r
def valid(text):
    try:return validate_draft(text)
    except ValueError as e:fail(422,str(e))
@app.put('/api/reviews/{rid}/draft')
def edit(req:Request,rid:str,p:Edit):
    with LOCK:
        s=session(req);writable(s);r=checked(s,rid,p.revision);r.update(draft=valid(p.draft),status='pending',revision=r['revision']+1);event(s,r,'edited');return snapshot(s)
@app.post('/api/reviews/{rid}/decision')
def decide(req:Request,rid:str,p:Decision):
    with LOCK:
        s=session(req);writable(s);r=checked(s,rid,p.revision)
        if p.action not in ('approved','rejected'):fail(422,'Choose approve or reject.')
        if p.action=='approved':valid(r['draft'])
        r.update(status=p.action,revision=r['revision']+1);event(s,r,p.action);return snapshot(s)
@app.get('/api/reviews/{rid}/approved')
def approved(req:Request,rid:str):
    with LOCK:
        r=find(session(req),rid)
        if r['status']!='approved':fail(409,'Human approval is required.')
        return {'draft':valid(r['draft'])}
@app.get('/api/reviews/{rid}/history')
def history(req:Request,rid:str):
    with LOCK:
        s=session(req);find(s,rid);return copy.deepcopy(s['history'].get(rid,[]))
@app.get('/api/export')
def export(req:Request):
    with LOCK:
        rs=[r for r in session(req)['rows'] if r['status']=='approved']
        if not rs:fail(409,'No approved responses to export.')
        f=io.StringIO();w=csv.writer(f);w.writerow(['review_id','approved_response','revision'])
        for r in rs:
            txt=valid(r['draft']);w.writerow([r['id'],("'"+txt if txt.lstrip().startswith(('=','+','-','@','\t','\r')) else txt),r['revision']])
        return Response(f.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=approved-responses.csv'})
def provider():
    global PROVIDER
    if PROVIDER is None:PROVIDER=Gemini()
    return PROVIDER

def execute(s,j,kind,batch,allrows):
    global ACTIVE
    try:
        result={'analyse':lambda:classify(provider(),batch),'drafts':lambda:drafts(provider(),batch),'insights':lambda:insights(provider(),allrows)}[kind]()
        with LOCK:
            if kind=='insights':s['insights']=result
            else:
                for r in s['rows']:
                    if r['id'] not in result:continue
                    if kind=='analyse':r['analysis']=result[r['id']]
                    else:r.update(draft=result[r['id']],status='pending',revision=r['revision']+1);event(s,r,'generated')
                if kind=='analyse':s['insights']=None
            j.update(status='completed',result=snapshot(s))
    except (ProviderError,ValueError):
        with LOCK:j.update(status='failed',detail='AI operation failed or returned invalid results. Completed work remains available.')
    except Exception:
        with LOCK:j.update(status='failed',detail='AI operation failed. Completed work remains available.')
    finally:
        with LOCK:s['busy']=False;s['seen']=time.monotonic();ACTIVE=False

def launch(req,kind,rid=None):
    global ACTIVE
    with LOCK:
        s=session(req);writable(s)
        if not s['privacy']:fail(409,'Confirm the collection contains only permitted, non-confidential reviews first.')
        rs=s['rows'];batch=[]
        if kind=='analyse':batch=[r for r in rs if not r['analysis']][:10]
        elif kind=='drafts':batch=[r for r in rs if r['analysis'] and (r['id']==rid if rid else not r['draft'])][:10]
        elif not any(r['analysis'] for r in rs):fail(409,'Analyse reviews first.')
        if kind!='insights' and not batch:
            if rid:fail(404,'Review not found or not analysed.')
            return snapshot(s)
        if not enabled():fail(503,'Live AI is not configured.')
        now=time.monotonic()
        while HISTORY and now-HISTORY[0]>=86400:HISTORY.popleft()
        if s['ai']>=24 or len(HISTORY)>=AI_DAY or sum(t>now-3600 for t in HISTORY)>=AI_HOUR:fail(429,'Public AI allowance reached. Completed batches remain available.')
        if ACTIVE:fail(429,'The AI service is busy. Try again shortly.')
        # Keep only the newest job; previous result is already in session state.
        s['jobs'].clear();id=secrets.token_urlsafe(16);j={'status':'running'};s['jobs'][id]=j;s['busy']=True;ACTIVE=True;s['ai']+=1;HISTORY.append(now)
        POOL.submit(execute,s,j,kind,copy.deepcopy(batch),copy.deepcopy(rs));return {'job_id':id}
@app.post('/api/analyse')
def analyse(req:Request):return launch(req,'analyse')
@app.post('/api/drafts')
def generate(req:Request,review_id:str|None=Body(default=None,embed=True)):return launch(req,'drafts',review_id)
@app.post('/api/insights')
def make_insights(req:Request):return launch(req,'insights')
@app.get('/api/jobs/{id}')
def job(req:Request,id:str):
    with LOCK:
        j=session(req)['jobs'].get(id)
        if not j:fail(404,'Job no longer available.')
        return copy.deepcopy(j)

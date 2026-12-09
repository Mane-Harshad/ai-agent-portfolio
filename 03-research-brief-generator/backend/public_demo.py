"""Bounded public research service. No local database or unrestricted network fetches."""
import copy,json,os,secrets,time,threading,subprocess,sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI,HTTPException,Request,File,Form,UploadFile
from fastapi.responses import JSONResponse,Response
from . import research,store,export
from .main import Scope,Revision,Selection,Claims,Derivation,SourceInput
from .core import Claim,derive,verify_claim
from .llm import Gemini,ProviderError
from decimal import InvalidOperation

RECORDED=json.loads((research.ROOT/'evaluation/product_results.json').read_text(encoding='utf-8'))
app=FastAPI(title='Research Intelligence Public API',docs_url=None,redoc_url=None,openapi_url=None)
LOCK=threading.RLock(); SESSIONS={}; LIMIT=12; TTL=1200; AI_HOUR=12; AI_DAY=24; AI_HISTORY=deque(); POOL=ThreadPoolExecutor(max_workers=1); ACTIVE=None; PROVIDER=None

def enabled(): return os.getenv('PUBLIC_DEMO_AI_ENABLED','').lower()=='true' and bool(os.getenv('GEMINI_API_KEY','').strip())
def fail(code,msg): raise HTTPException(code,msg)
class BodyLimit:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        if scope['method'] in ('POST','PUT','PATCH'):
            data=bytearray()
            while True:
                m=await receive()
                if m['type']=='http.disconnect': return
                data.extend(m.get('body',b''))
                if len(data)>1_100_000:
                    return await JSONResponse({'detail':'Request exceeds 1 MB upload allowance.'},413)(scope,receive,send)
                if not m.get('more_body'):break
            sent=False
            async def replay():
                nonlocal sent
                if sent:return await receive()
                sent=True;return {'type':'http.request','body':bytes(data),'more_body':False}
            return await self.app(scope,replay,send)
        return await self.app(scope,receive,send)
app.add_middleware(BodyLimit)
@app.middleware('http')
async def cache_policy(req,call_next):
    r=await call_next(req);r.headers['Cache-Control']='no-store';r.headers['X-Content-Type-Options']='nosniff';return r
@app.exception_handler(ValueError)
@app.exception_handler(InvalidOperation)
async def invalid(req,exc):return JSONResponse({'detail':'Invalid input or evidence. Review the source content and claim fields.'},400)
@app.exception_handler(KeyError)
async def missing(req,exc):return JSONResponse({'detail':'Requested record is unavailable.'},404)

def purge():
    now=time.monotonic()
    for k,s in list(SESSIONS.items()):
        if now-s['seen']>TTL and not s['busy']:del SESSIONS[k]

def session(req):
    purge();token=req.headers.get('x-demo-session','');s=SESSIONS.get(token)
    if not s:fail(401,'Session expired. Reload to start a new temporary session.')
    s['seen']=time.monotonic();return s

def writable(s):
    if s['busy']:fail(409,'A research operation is already running.')
    s['writes']+=1
    if s['writes']>80:fail(429,'Session operation limit reached.')

def project(s,id,revision=None):
    p=s['projects'].get(id)
    if not p:fail(404,'Research project not found.')
    if revision is not None and revision!=p['revision']:fail(409,'Research changed. Reload before continuing.')
    return copy.deepcopy(p)

def edit(s,id,r):
    writable(s)
    if id==RECORDED['id']:fail(403,'Recorded research is read-only. Create new research to experiment.')
    return project(s,id,r.revision)

def save(s,p):
    p['revision']+=1;s['projects'][p['id']]=copy.deepcopy(p);return p

def limit_fields(c):
    if any(len(str(c.get(k,'')))>120 for k in ('unit','period','geography','value','id','source_id')) or any(len(x)>120 for x in c.get('evidence_ids',[])):raise ValueError('Field too long')

def source(s,title,publisher,url,published,text,kind):
    writable(s)
    if len(s['sources'])>=10:fail(429,'Source library limit reached.')
    if not (1<=len(title)<=160 and 1<=len(publisher)<=120 and 1<=len(url)<=1000 and len(published)<=80 and 1<=len(text)<=12000):fail(400,'Source fields or text exceed the public limits (12,000 characters).')
    item=research.make_source(title,publisher,url,published,text,kind);s['sources'].setdefault(item['id'],item);return item

@app.get('/api/health')
def health():return {'status':'ready','mode':'public-demo','ai_enabled':enabled(),'api_version':1}
@app.post('/api/session')
def start_session():
    with LOCK:
        purge()
        if len(SESSIONS)>=LIMIT:fail(503,'Demo capacity reached. Recorded results remain available.')
        token=secrets.token_urlsafe(32);SESSIONS[token]={'seen':time.monotonic(),'projects':{RECORDED['id']:copy.deepcopy(RECORDED)},'sources':{s['id']:copy.deepcopy(s) for s in RECORDED['sources']},'jobs':{},'busy':False,'writes':0,'ai':0};return {'token':token}
@app.get('/api/projects')
def projects(req:Request):
    with LOCK:return copy.deepcopy(list(session(req)['projects'].values()))[::-1]
@app.get('/api/sources')
def sources(req:Request):
    with LOCK:return copy.deepcopy(list(session(req)['sources'].values()))
@app.get('/api/projects/{id}')
def get_project(id:str,req:Request):
    with LOCK:return project(session(req),id)
@app.post('/api/projects')
def create(r:Scope,req:Request):
    with LOCK:
        s=session(req);writable(s)
        if len(s['projects'])>=4:fail(429,'Maximum three new research projects per session.')
        p=store.new_project(r.model_dump());s['projects'][p['id']]=copy.deepcopy(p);return p
@app.post('/api/sources')
def add(r:SourceInput,req:Request):
    with LOCK:
        s=session(req)
        if r.fetch:fail(400,'Public mode uses pasted source text or uploaded documents. Open the publication and provide permitted material.')
        return source(s,r.title,r.publisher,r.url,r.published,r.text,'Provided text')
@app.post('/api/sources/upload')
def upload(req:Request,title:str=Form(...),publisher:str=Form(...),url:str=Form(...),published:str=Form(''),file:UploadFile=File(...)):
    with LOCK:
        s=session(req);writable(s);data=file.file.read(1_000_001)
        if len(data)>1_000_000:fail(413,'Maximum upload size is 1 MB.')
        name=(file.filename or '').lower()
        if name.endswith(('.txt','.md')):text=data.decode('utf-8')
        elif name.endswith('.pdf'):
            try:
                result=subprocess.run([sys.executable,str(research.ROOT/'deployment/read_pdf.py')],input=data,capture_output=True,timeout=8,check=True);text=result.stdout.decode('utf-8')
            except (subprocess.SubprocessError,UnicodeError):fail(400,'PDF could not be read within public processing limits.')
        else:fail(400,'Use PDF, TXT or MD.')
        return source(s,title,publisher,url,published,text,'Uploaded document')
@app.post('/api/projects/{id}/sources')
def select(id:str,r:Selection,req:Request):
    with LOCK:
        s=session(req);p=edit(s,id,r);ids=list(dict.fromkeys(r.source_ids))
        if not 1<=len(ids)<=4:fail(400,'Select up to four sources.')
        selected=[s['sources'][x] for x in ids]
        if ids==[x['id'] for x in p['sources']]:return p
        p['sources']=copy.deepcopy(selected);p['evidence']=[];store.invalidate(p,'Source selection changed',True);return save(s,p)
@app.post('/api/projects/{id}/claims')
def claims(id:str,r:Claims,req:Request):
    with LOCK:
        s=session(req);p=edit(s,id,r);p['claims']=[c.model_dump() for c in r.claims]
        for c in p['claims']:limit_fields(c)
        store.invalidate(p,'Brief edited');return save(s,p)
@app.post('/api/projects/{id}/derive')
def calculated(id:str,r:Derivation,req:Request):
    with LOCK:
        s=session(req);p=edit(s,id,r);es=research.evidence_for(p);a,b=es[r.first],es[r.second]
        if r.operation not in ('share','growth','difference') or r.first==r.second or len(p['claims'])>=8:fail(400,'Choose distinct compatible inputs; maximum eight claims.')
        v,u=derive(r.operation,a,b);c=Claim(section=r.section,metric=f'{r.operation.title()}: {a["metric"]} / {b["metric"]}',value=v,unit=u,period=f'{a["period"]} / {b["period"]}',geography=a['geography'],kind='derived',evidence_ids=[r.first,r.second],operation=r.operation).model_dump();limit_fields(c);p['claims'].append(c);store.invalidate(p,'Calculated claim added');return save(s,p)
@app.post('/api/projects/{id}/approve')
def approve(id:str,r:Revision,req:Request):
    with LOCK:
        s=session(req);p=edit(s,id,r)
        if not r.privacy_confirmed:fail(400,'Confirm review of claims and original sources.')
        export.pdf(p);p['approved']=True;p['history'].append(store.event('Brief approved in visitor session'));return save(s,p)
@app.get('/api/projects/{id}/export/{kind}')
def download(id:str,kind:str,req:Request):
    with LOCK:
        p=project(session(req),id)
        if not p['approved']:fail(403,'Human approval required before export.')
        if kind=='pdf':return Response(export.pdf(p),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="market-brief.pdf"'})
        if kind=='md':return Response(export.markdown(p),media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="market-brief.md"'})
        fail(404,'Unknown export format.')

def provider():
    global PROVIDER
    if PROVIDER is None:PROVIDER=Gemini()
    return PROVIDER

def execute(s,j,p,action):
    global ACTIVE
    try:
        if action=='extract':
            p['evidence']=research.extract(p,provider())
            for e in p['evidence']:limit_fields(e)
            store.invalidate(p,'Evidence extracted',True)
        elif action=='generate':
            p['claims']=research.generate(p,provider())
            for c in p['claims']:limit_fields(c)
            store.invalidate(p,'Brief generated')
        else:
            p['verification']=research.verify(p,provider());p['approved']=False;p['history'].append(store.event('Claim verification completed'))
        with LOCK:j.update(status='completed',result=save(s,p))
    except Exception:
        with LOCK:j.update(status='failed',detail='AI processing failed or returned invalid evidence. Your research is unchanged. Check usage or retry later.')
    finally:
        with LOCK:s['busy']=False;ACTIVE=None;s['seen']=time.monotonic()
@app.post('/api/projects/{id}/{action}')
def run(id:str,action:str,r:Revision,req:Request):
    global ACTIVE
    if action not in ('extract','generate','verify'):fail(404,'Unknown operation.')
    with LOCK:
        s=session(req);p=edit(s,id,r)
        if not r.privacy_confirmed:fail(400,'Confirm public and non-confidential material before AI processing.')
        if not enabled():fail(503,'Live AI is not configured.')
        needed={'extract':'sources','generate':'evidence','verify':'claims'}[action]
        if not p[needed]:fail(400,'Complete the preceding research step first.')
        now=time.monotonic()
        while AI_HISTORY and now-AI_HISTORY[0]>=86400:AI_HISTORY.popleft()
        if ACTIVE is not None:fail(429,'Another AI operation is running. Try again shortly.')
        if s['ai']>=9 or len(AI_HISTORY)>=AI_DAY or sum(now-x<3600 for x in AI_HISTORY)>=AI_HOUR:fail(429,'Public AI usage limit reached. Recorded research remains available.')
        s['ai']+=1;AI_HISTORY.append(now);jid=secrets.token_hex(16);j={'status':'running'};s['jobs'][jid]=j;s['busy']=True;ACTIVE=jid;POOL.submit(execute,s,j,p,action);return {'job_id':jid,'status':'running'}
@app.get('/api/jobs/{id}')
def job(id:str,req:Request):
    with LOCK:
        s=session(req)
        if id not in s['jobs']:fail(404,'Job not found.')
        return copy.deepcopy(s['jobs'][id])

import os,copy,json
from dotenv import load_dotenv
from fastapi import FastAPI,HTTPException,UploadFile,File,Form,Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from . import store,research,export
from .core import Claim,canonical,derive
from .llm import Gemini,ProviderError
from decimal import InvalidOperation
load_dotenv(research.ROOT/'.env')
app=FastAPI(title='Research Intelligence')
provider=None

def ai():
    global provider
    if provider is None: provider=Gemini()
    return provider

@app.middleware('http')
async def local_boundary(request:Request,call_next):
    # This is a single-user local application. Reject cross-origin mutating browser requests.
    if request.url.path.startswith('/api/') and request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if origin and origin.rstrip('/')!=str(request.base_url).rstrip('/'):
            return Response('Cross-origin request denied',status_code=403)
    return await call_next(request)

@app.exception_handler(ValueError)
async def value_error(req,exc): return Response(json.dumps({'detail':str(exc)[:350]}),status_code=400,media_type='application/json')
@app.exception_handler(KeyError)
async def missing(req,exc): return Response(json.dumps({'detail':'Requested record or evidence is unavailable.'}),status_code=404,media_type='application/json')
@app.exception_handler(RuntimeError)
async def conflict(req,exc): return Response(json.dumps({'detail':str(exc)[:350]}),status_code=409,media_type='application/json')
@app.exception_handler(ProviderError)
async def provider_error(req,exc): return Response(json.dumps({'detail':'AI request unsuccessful. Your saved research is unchanged. Check configuration or try again.'}),status_code=503,media_type='application/json')
@app.exception_handler(InvalidOperation)
async def invalid_number(req,exc): return Response('{"detail":"Invalid numerical value."}',status_code=400,media_type='application/json')

class Scope(BaseModel):
    topic:str=Field(min_length=1,max_length=100); geography:str=Field(min_length=1,max_length=60); period:str=Field(min_length=1,max_length=80); objective:str=Field(min_length=1,max_length=70); audience:str=Field(min_length=1,max_length=70)
class Revision(BaseModel): revision:int; privacy_confirmed:bool=False
class Selection(Revision): source_ids:list[str]=Field(max_length=8)
class Claims(Revision): claims:list[Claim]=Field(min_length=1,max_length=8)
class Derivation(Revision): operation:str; first:str; second:str; section:str='Growth'
class SourceInput(BaseModel): title:str=Field(min_length=1,max_length=160);publisher:str=Field(min_length=1,max_length=120);url:str=Field(min_length=1,max_length=1000);published:str='';text:str=Field(default='',max_length=40000);fetch:bool=False

def current(id,req):
    p=store.get(id)
    if req.revision!=p['revision']: raise RuntimeError('Research has changed. Reload before continuing.')
    return p

def consent(req):
    if not req.privacy_confirmed: raise ValueError('Review the material for personal and confidential information and confirm before AI processing.')

@app.get('/api/projects')
def projects():return store.list_projects()
@app.post('/api/projects')
def create(s:Scope):return store.create(s.model_dump())
@app.get('/api/projects/{id}')
def project(id:str):return store.get(id)
@app.get('/api/sources')
def sources():return store.library()
@app.post('/api/sources')
def add_source(s:SourceInput):
    try: text=research.fetch_source(s.url) if s.fetch else s.text
    except (research.httpx.HTTPError,OSError):raise ValueError('Could not retrieve the source. Upload a permitted copy or paste a summary instead.')
    return store.add_source(research.make_source(s.title,s.publisher,s.url,s.published,text,'Retrieved webpage' if s.fetch else 'Provided text'))
@app.post('/api/sources/upload')
async def upload(title:str=Form(...),publisher:str=Form(...),url:str=Form(...),published:str=Form(''),file:UploadFile=File(...)):
    data=await file.read(5_000_001)
    if len(data)>5_000_000:raise ValueError('Maximum upload size is 5 MB')
    try:
        if file.filename.lower().endswith('.pdf'):text=research.pdf_text(data)
        elif file.filename.lower().endswith(('.txt','.md')):text=data.decode('utf-8')
        else:raise ValueError('Upload PDF, TXT or MD')
    except (UnicodeError, research.fitz.FileDataError):raise ValueError('Could not read the document')
    return store.add_source(research.make_source(title,publisher,url,published,text,'Uploaded document'))
@app.post('/api/projects/{id}/sources')
def select(id:str,r:Selection):
    p=current(id,r); ss={s['id']:s for s in store.library()}; selected=[ss[x] for x in dict.fromkeys(r.source_ids)]
    if [s['id'] for s in selected]==[s['id'] for s in p['sources']]:return p
    p['sources']=selected;p['evidence']=[];store.invalidate(p,'Source selection changed',True);return store.save(p,r.revision)
@app.post('/api/projects/{id}/extract')
def extract(id:str,r:Revision):
    p=current(id,r);consent(r)
    if not p['sources']:raise ValueError('Select sources first')
    p['evidence']=research.extract(p,ai());store.invalidate(p,'Evidence extracted',True);return store.save(p,r.revision)
@app.post('/api/projects/{id}/generate')
def generate(id:str,r:Revision):
    p=current(id,r);consent(r)
    if not p['evidence']:raise ValueError('Extract evidence first')
    p['claims']=research.generate(p,ai());store.invalidate(p,'Brief generated');return store.save(p,r.revision)
@app.post('/api/projects/{id}/claims')
def edit(id:str,r:Claims):
    p=current(id,r);p['claims']=[c.model_dump() for c in r.claims];store.invalidate(p,'Brief edited');return store.save(p,r.revision)
@app.post('/api/projects/{id}/derive')
def calculated(id:str,r:Derivation):
    p=current(id,r);es=research.evidence_for(p);a,b=es[r.first],es[r.second]
    if r.operation not in ('share','growth','difference') or len(p['claims'])>=8 or r.first==r.second:raise ValueError('Choose a valid calculation and distinct inputs; maximum eight claims.')
    v,u=derive(r.operation,a,b);c=Claim(section=r.section,metric=f'{r.operation.title()}: {a["metric"]} / {b["metric"]}',value=v,unit=u,period=f'{a["period"]} / {b["period"]}',geography=a['geography'],kind='derived',evidence_ids=[r.first,r.second],operation=r.operation)
    p['claims'].append(c.model_dump());store.invalidate(p,'Calculated claim added');return store.save(p,r.revision)
@app.post('/api/projects/{id}/verify')
def verify(id:str,r:Revision):
    p=current(id,r);consent(r)
    if not p['claims']:raise ValueError('Generate a brief first')
    p['verification']=research.verify(p,ai());p['approved']=False;p['history'].append(store.event('Claim verification completed'));return store.save(p,r.revision)
@app.post('/api/projects/{id}/approve')
def approve(id:str,r:Revision):
    p=current(id,r)
    if not r.privacy_confirmed:raise ValueError('Confirm that you reviewed all claims and original sources.')
    export.pdf(p);p['approved']=True;p['history'].append(store.event('Brief approved by user'));return store.save(p,r.revision)
@app.get('/api/projects/{id}/export/{kind}')
def download(id:str,kind:str):
    p=store.get(id)
    if not p['approved']:raise HTTPException(403,'Human approval required before export')
    if kind=='pdf':return Response(export.pdf(p),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="market-brief.pdf"'})
    if kind=='md':return Response(export.markdown(p),media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="market-brief.md"'})
    raise HTTPException(404)
app.mount('/',StaticFiles(directory=research.ROOT/'frontend',html=True),name='frontend')

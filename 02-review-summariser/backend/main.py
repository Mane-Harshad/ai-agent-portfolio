from pathlib import Path
import os,threading,json,csv,io
from fastapi import FastAPI,HTTPException,Body,UploadFile,File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,Field
from dotenv import load_dotenv
from .database import db,rows,replace,load_sample,getmeta,setmeta,history,unpack
from .preprocessing import parse_csv
from .analyser import classify,drafts,aggregate,insights,validate_draft
from .llm import Gemini,ProviderError
ROOT=Path(__file__).resolve().parents[1];load_dotenv(ROOT/'.env');os.environ.setdefault('GEMINI_MIN_INTERVAL_SECONDS','5');lock=threading.RLock();provider=None
app=FastAPI(title='Review Intelligence',docs_url=None,redoc_url=None,openapi_url=None)
def get_provider():
    global provider
    if provider is None:provider=Gemini()
    return provider
def batch_size():return min(10,max(1,int(os.getenv('REVIEW_BATCH_SIZE','10'))))
def revalidate_approvals(c):
    """Invalidate legacy approvals that no longer pass the current guard."""
    revoked=[]
    for r in rows(c):
        if r['status']!='approved':continue
        try:validate_draft(r['draft'])
        except ValueError:
            rev=r['revision']+1
            c.execute("UPDATE reviews SET status='pending',revision=? WHERE id=?",(rev,r['id']))
            history(c,r['id'],'approval requires renewed review',rev)
            revoked.append(r['id'])
    return revoked

def snapshot(c):
    revalidate_approvals(c)
    rs=rows(c);return {'reviews':rs,'metrics':aggregate(rs),'insights':getmeta(c,'insights'),'privacy_confirmed':getmeta(c,'privacy_confirmed',False),'fingerprint':getmeta(c,'fingerprint'),'property':rs[0]['property'] if rs else None}
def fail(e):raise HTTPException(503 if isinstance(e,ProviderError) else 422,str(e))
def adaptive(fn, batch):
    # If structured validation rejects a batch, retry a smaller prefix. Only validated records are saved.
    while True:
        try:return fn(get_provider(),batch),batch
        except ValueError:
            if len(batch)<=1:raise
            batch=batch[:max(1,len(batch)//2)]

def allowed(c):
    if not getmeta(c,'privacy_confirmed',False):raise HTTPException(409,'Review the imported data and confirm it contains no personal or confidential information first.')
@app.get('/api/state')
def state():
    with lock,db() as c:load_sample(c);return snapshot(c)
@app.post('/api/import')
def import_reviews(file:UploadFile=File(...)):
    try: records=parse_csv(file.file.read(2_000_001))
    except ValueError as e:fail(e)
    with lock,db() as c:replace(c,records);return snapshot(c)
@app.post('/api/privacy')
def privacy(confirmed:bool=Body(embed=True)):
    with lock,db() as c:load_sample(c);setmeta(c,'privacy_confirmed',confirmed);return snapshot(c)
@app.post('/api/analyse')
def analyse():
    with lock,db() as c:
        load_sample(c);allowed(c); rs=rows(c); batch=[r for r in rs if not r['analysis']][:batch_size()]
        if not batch:return snapshot(c)
        try:out,batch=adaptive(classify,batch)
        except (ProviderError,ValueError) as e:fail(e)
        for rid,a in out.items():c.execute('UPDATE reviews SET analysis=? WHERE id=?',(json.dumps(a),rid))
        setmeta(c,'insights',None);return snapshot(c)
@app.post('/api/insights')
def make_insights():
    with lock,db() as c:
        allowed(c)
        try:out=insights(get_provider(),rows(c))
        except (ProviderError,ValueError) as e:fail(e)
        setmeta(c,'insights',out);return snapshot(c)
@app.post('/api/drafts')
def make_drafts(review_id:str|None=Body(default=None,embed=True)):
    with lock,db() as c:
        allowed(c);rs=rows(c)
        batch=[r for r in rs if r['analysis'] and (r['id']==review_id if review_id else not r['draft'])][:batch_size()]
        if not batch:
            if review_id:raise HTTPException(404,'Review not found or not analyzed.')
            return snapshot(c)
        try:out,batch=adaptive(drafts,batch)
        except (ProviderError,ValueError) as e:fail(e)
        for r in batch:
            rid=r['id'];rev=r['revision']+1;c.execute("UPDATE reviews SET draft=?,status='pending',revision=? WHERE id=?",(out[rid],rev,rid));history(c,rid,'generated',rev)
        return snapshot(c)
class Edit(BaseModel):
    draft:str=Field(min_length=1,max_length=1600);revision:int=Field(ge=0)
class Decision(BaseModel):
    action:str;revision:int=Field(ge=0)
def getrow(c,rid,rev):
    r=c.execute('SELECT * FROM reviews WHERE id=?',(rid,)).fetchone()
    if not r:raise HTTPException(404,'Review not found.')
    r=unpack(r)
    if r['revision']!=rev:raise HTTPException(409,'Response changed. Refresh and try again.')
    if r['draft'] is None:raise HTTPException(409,'Generate a draft first.')
    return r
@app.put('/api/reviews/{rid}/draft')
def edit(rid:str,p:Edit):
    with lock,db() as c:
        r=getrow(c,rid,p.revision)
        try:txt=validate_draft(p.draft)
        except ValueError as e:fail(e)
        rev=r['revision']+1;c.execute("UPDATE reviews SET draft=?,status='pending',revision=? WHERE id=?",(txt,rev,rid));history(c,rid,'edited',rev);return snapshot(c)
@app.post('/api/reviews/{rid}/decision')
def decide(rid:str,p:Decision):
    if p.action not in ('approved','rejected'):raise HTTPException(422,'Choose approve or reject.')
    with lock,db() as c:
        r=getrow(c,rid,p.revision)
        if p.action=='approved':
            try:validate_draft(r['draft'])
            except ValueError as e:fail(e)
        rev=r['revision']+1;c.execute('UPDATE reviews SET status=?,revision=? WHERE id=?',(p.action,rev,rid));history(c,rid,p.action,rev);return snapshot(c)
@app.get('/api/reviews/{rid}/approved')
def approved(rid:str):
    # Commit the revalidation even when no approved draft remains.
    with lock,db() as c:
        revalidate_approvals(c)
        r=c.execute("SELECT draft FROM reviews WHERE id=? AND status='approved'",(rid,)).fetchone()
    if not r:raise HTTPException(409,'Human approval is required.')
    return {'draft':r[0]}
def safe_cell(v):return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r')) else v
@app.get('/api/export')
def export():
    with lock,db() as c:
        revalidate_approvals(c)
        rs=[r for r in rows(c) if r['status']=='approved']
    if not rs:raise HTTPException(409,'No approved responses to export.')
    f=io.StringIO();w=csv.writer(f);w.writerow(['review_id','approved_response','revision']);w.writerows([[r['id'],safe_cell(r['draft']),r['revision']] for r in rs]);return Response(f.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=approved-responses.csv'})
@app.get('/api/reviews/{rid}/history')
def audit(rid:str):
    with db() as c:return [dict(r) for r in c.execute('SELECT action,revision,at FROM history WHERE review_id=? ORDER BY id',(rid,))]
@app.get('/')
def index():return FileResponse(ROOT/'frontend/index.html')
app.mount('/static',StaticFiles(directory=ROOT/'frontend'),name='static')

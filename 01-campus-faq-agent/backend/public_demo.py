"""Public, stateless FAQ API. Do not mount the unrestricted local application."""
import os
import secrets
import threading
import time
from collections import deque, Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from .ingestion import load_documents
from .guardrails import REFUSAL, check_question
from .agent import Agent
from .llm import Gemini

DOCS = load_documents()
IDS = {s['id'] for d in DOCS for s in d['sections']}
ERROR = {'status':'error','answer':'Unable to respond right now. Please try again.','citations':[]}

class Question(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1,max_length=500)

class Feedback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    rating: Literal['helpful','needs_review']
    passage_ids: list[str] = Field(default_factory=list,max_length=6)

class BodyLimit:
    def __init__(self, app): self.app=app
    async def __call__(self, scope, receive, send):
        if scope['type']!='http' or scope['method'] not in ('POST','PUT','PATCH'):
            return await self.app(scope,receive,send)
        data=bytearray()
        while True:
            msg=await receive()
            if msg['type']=='http.disconnect': return
            data.extend(msg.get('body',b''))
            if len(data)>8192:
                return await JSONResponse({'detail':'Request too large.'},413)(scope,receive,send)
            if not msg.get('more_body'): break
        delivered=False
        async def replay():
            nonlocal delivered
            if delivered: return await receive()
            delivered=True
            return {'type':'http.request','body':bytes(data),'more_body':False}
        return await self.app(scope,replay,send)

def build_agent():
    from .public_retrieval import PublicRetriever
    if not os.getenv('GEMINI_API_KEY','').strip(): return None
    return Agent(PublicRetriever(DOCS), Gemini(), 'rag')

class Service:
    def __init__(self,agent):
        self.agent=agent; self.lock=threading.Lock(); self.jobs={}; self.calls=deque(); self.feedback_calls=deque(); self.feedback=Counter(); self.running=False
        self.pool=ThreadPoolExecutor(max_workers=1)
    def prune(self,now):
        while self.calls and self.calls[0]<=now-86400: self.calls.popleft()
        for key,job in list(self.jobs.items()):
            if job['state']=='complete' and now-job['finished']>600: del self.jobs[key]
    def submit(self,q):
        if check_question(q): return {'state':'complete','result':{'status':'refused','answer':REFUSAL,'citations':[]}}
        if not self.agent: raise HTTPException(503,'Live answering is not configured.')
        now=time.monotonic()
        with self.lock:
            self.prune(now)
            if self.running: raise HTTPException(429,'The assistant is busy. Please retry shortly.')
            if len(self.calls)>=30 or sum(t>now-3600 for t in self.calls)>=12: raise HTTPException(429,'Public question allowance reached. Please try later.')
            if len(self.jobs)>=40: raise HTTPException(429,'Please try later.')
            key=secrets.token_urlsafe(32); self.jobs[key]={'state':'pending'}; self.calls.append(now); self.running=True
            self.pool.submit(self.run,key,q)
        return {'state':'pending','job_id':key}
    def run(self,key,q):
        try:
            result=self.agent.answer(q)
            public={k:result[k] for k in ('status','answer','citations')} if result['status'] in ('answered','refused') else ERROR.copy()
        except Exception:
            public=ERROR.copy()
        finally:
            with self.lock:
                self.jobs[key]={'state':'complete','result':public,'finished':time.monotonic()}; self.running=False
    def poll(self,key):
        with self.lock:
            self.prune(time.monotonic())
            job=self.jobs.get(key)
            if not job: raise HTTPException(404,'Answer request expired or not found.')
            return {k:v for k,v in job.items() if k!='finished'}
    def rate(self,body):
        if not set(body.passage_ids)<=IDS: raise HTTPException(400,'Unknown source ID')
        now=time.monotonic()
        with self.lock:
            while self.feedback_calls and self.feedback_calls[0]<=now-3600: self.feedback_calls.popleft()
            if len(self.feedback_calls)>=120: raise HTTPException(429,'Feedback limit reached.')
            self.feedback_calls.append(now); self.feedback[body.rating]+=1
            for sid in set(body.passage_ids): self.feedback[(body.rating,sid)]+=1
        return {'saved':True,'note':'Anonymous aggregate feedback accepted for this server session.'}


def create_app(factory=build_agent):
    @asynccontextmanager
    async def lifespan(app):
        app.state.service=Service(factory())
        try: yield
        finally: app.state.service.pool.shutdown(wait=True)
    api=FastAPI(title='Campus FAQ public API',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    api.add_middleware(BodyLimit)
    @api.middleware('http')
    async def no_cache(request,call_next):
        response=await call_next(request); response.headers['Cache-Control']='no-store'; return response
    @api.get('/api/health')
    def health():
        return {'status':'ready','mode':'public-demo','ai_enabled':api.state.service.agent is not None,'retrieval':'quantized-minilm-onnx','documents':len(DOCS),'passages':len(IDS)}
    @api.get('/api/sources')
    def sources(): return DOCS
    @api.post('/api/ask',status_code=202)
    def ask(body:Question): return api.state.service.submit(body.question)
    @api.get('/api/answers/{job_id}')
    def answer(job_id:str):
        if len(job_id)!=43: raise HTTPException(404,'Answer request not found.')
        return api.state.service.poll(job_id)
    @api.post('/api/feedback')
    def feedback(body:Feedback): return api.state.service.rate(body)
    return api

app=create_app()

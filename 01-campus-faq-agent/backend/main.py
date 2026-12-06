import json,os,threading
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from typing import Literal
from dotenv import load_dotenv
from .ingestion import ROOT,load_documents
from .retrieval import Retriever
from .agent import Agent
from .llm import Gemini,ProviderError
load_dotenv(ROOT/'.env')
app=FastAPI(title='Campus FAQ Agent',version='2.0')
lock=threading.Lock(); cache={}; docs=load_documents()

def get_agent():
    mode=os.getenv('ANSWER_MODE','offline'); kind=os.getenv('RETRIEVER','lexical' if mode=='offline' else 'semantic')
    if mode not in ('rag','offline'): raise ValueError('Web app supports rag or offline modes only.')
    if mode=='offline': kind='lexical'
    with lock:
        if 'agent' not in cache:
            provider=Gemini() if mode=='rag' else None
            cache['agent']=Agent(Retriever(docs,kind),provider,mode)
        return cache['agent']
class Question(BaseModel): question:str=Field(min_length=1,max_length=500)
class Feedback(BaseModel): rating:Literal['helpful','needs_review']; passage_ids:list[str]=Field(default_factory=list,max_length=6)
@app.get('/api/health')
def health(): return {'status':'available','documents':len(docs),'passages':sum(len(d['sections']) for d in docs)}
@app.get('/api/sources')
def sources(): return docs
@app.post('/api/ask')
def ask(body:Question):
    try:
        result=get_agent().answer(body.question)
        # Keep diagnostic metadata in the agent/evaluator, not the public API.
        return {k:result[k] for k in ('status','answer','citations')} if result['status']!='error' else {'status':'error','answer':'Unable to respond right now. Please try again.','citations':[]}
    except (ProviderError,ImportError,ValueError,OSError,RuntimeError) as exc:
        raise HTTPException(503,'Unable to respond right now. Please try again.') from exc
@app.post('/api/feedback')
def feedback(body:Feedback):
    valid={s['id'] for d in docs for s in d['sections']}
    if not set(body.passage_ids)<=valid: raise HTTPException(400,'Unknown source ID')
    path=ROOT/'data'/'runtime'/'feedback.jsonl'; path.parent.mkdir(exist_ok=True)
    with lock,path.open('a',encoding='utf-8') as f: f.write(body.model_dump_json()+'\n')
    return {'saved':True,'note':'Anonymous rating saved locally; no question or answer stored.'}
@app.get('/')
def home(): return FileResponse(ROOT/'frontend'/'index.html')
app.mount('/assets',StaticFiles(directory=ROOT/'frontend'),name='assets')

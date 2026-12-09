from copy import deepcopy
import pytest, csv, io, time, zipfile
from pathlib import Path
from backend.core import FIELDS
from backend.llm import ProviderError
from fastapi.testclient import TestClient
from backend import public_demo as demo
from deployment.build_snapshot import build

@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("PUBLIC_DEMO_AI_ENABLED",raising=False)
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    with demo.LOCK:demo.SESSIONS.clear();demo.GLOBAL.clear();demo.LIVE_STARTS.clear();demo.ACTIVE_JOBS.clear();demo.LIVE_JOBS.clear()
    with TestClient(demo.app) as c:yield c
    with demo.LOCK:demo.SESSIONS.clear();demo.GLOBAL.clear();demo.LIVE_STARTS.clear();demo.ACTIVE_JOBS.clear();demo.LIVE_JOBS.clear()

def token(client):return {'X-Demo-Session':client.post('/api/session',json={}).json()['token']}
def execute(client,h,**kw):return client.post('/api/run',headers=h,json={'config':demo.SNAPSHOT['runs'][0]['config'],'live':False,**kw})
def test_snapshot_is_genuine_and_approved():
    assert build()==demo.SNAPSHOT
    r=demo.SNAPSHOT['runs'][0];assert r['metrics']['exceptions']==46 and r['approved'] and r['model_calls']==7
    assert len(demo.ROWS)==100

def test_public_service_has_no_unrestricted_endpoints(client):
    assert client.get('/api/health').json()=={'status':'ready','mode':'public-demo','ai_enabled':False,'api_version':2}
    assert client.post('/api/import',files={'file':('data.csv',b'a,b')}).status_code==401
    assert client.get('/docs').status_code==404
    assert client.post('/api/session',content=b'x'*8193).status_code==413
    assert execute(client,{}).status_code==401
    h=token(client);assert execute(client,h,live=True).status_code==403
    assert client.post('/api/run/'+demo.RECORDED+'/approve',headers=h,json={'revision':2,'confirm':True}).status_code==404

def test_sessions_are_isolated_and_approval_is_revision_aware(client):
    baseline=deepcopy(demo.SNAPSHOT);a,b=token(client),token(client)
    r=execute(client,a).json();assert r['metrics']==baseline['runs'][0]['metrics'] and r['model_calls']==0 and r['note_mode']=='local' and r['demo_session']
    assert all(t['origin']=='controller' for t in r['trace'])
    url='/api/run/'+r['id'];payload={'revision':1,'confirm':True}
    assert client.post(url+'/approve',headers=b,json=payload).status_code==404
    assert len(client.get('/api/state',headers=b).json()['runs'])==1
    assert client.post(url+'/approve',headers=a,json=payload).json()['approved']
    eid=r['exceptions'][0]['id'];change={'revision':1,'status':'Acknowledged','reason':'Demo review'}
    result=client.post(url+'/exception/'+eid,headers=a,json=change).json();assert not result['approved'] and result['revision']==2
    assert client.post(url+'/approve',headers=a,json=payload).status_code==409
    assert client.get(url+'/export/pdf',headers=a).status_code==400
    assert client.post(url+'/approve',headers=a,json={'revision':2,'confirm':True}).json()['approved']
    assert client.get(url+'/export/pdf',headers=a).content.startswith(b'%PDF')
    assert demo.SNAPSHOT==baseline

def test_rate_limit_and_expiry(client):
    h=token(client);assert execute(client,h).status_code==200;assert execute(client,h).status_code==429
    demo.SESSIONS[h['X-Demo-Session']]['last']-=demo.TTL+1
    assert client.get('/api/state',headers=h).status_code==401

def test_cap_and_session_token(client,monkeypatch):
    monkeypatch.setattr(demo,'MAX_SESSIONS',1);a=token(client)
    assert client.post('/api/session',json={}).status_code==503
    assert client.get('/api/state',headers={'X-Demo-Session':'invalid'}).status_code==401


def csv_sample(rows=2,changed=False):
    buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=FIELDS);w.writeheader()
    for i in range(rows):
        row={k:demo.ROWS[0][k] for k in FIELDS};row['record_id']=f'CUSTOM-{i}';row['sku']=f'ITEM-{i}';row['product_name']='CUSTOM PRODUCT';w.writerow(row)
    return buf.getvalue().encode()

def upload(client,h,data=None,filename='test.csv',**form):
    return client.post('/api/import',headers=h,files={'file':(filename,data if data is not None else csv_sample())},data=form)

def test_import_preview_mapping_and_isolation(client):
    a,b=token(client),token(client)
    assert upload(client,a).json()['count']==2
    assert len(client.get('/api/state',headers=a).json()['rows'])==100
    assert upload(client,a,commit='true').status_code==400
    assert upload(client,a,commit='true',confirmed='true').status_code==200
    state=client.get('/api/state',headers=a).json();assert len(state['rows'])==2 and state['dataset']['filename']=='test.csv'
    assert len(client.get('/api/state',headers=b).json()['rows'])==100
    r=execute(client,a).json();assert r['metrics']['records']==2 and r['dataset']=='test.csv'
    url='/api/run/'+r['id'];assert client.get(url+'/records?row=2',headers=a).json()['rows'][0]['product_name']=='CUSTOM PRODUCT'
    assert client.get(url+'/records',headers=b).status_code==404
    assert client.get('/api/run/'+demo.RECORDED+'/records?row=2').json()['rows'][0]['product_name']!='CUSTOM PRODUCT'
    assert upload(client,a,csv_sample(3),commit='true',confirmed='true').status_code==200
    assert len(client.get(url+'/records',headers=a).json()['rows'])==2
    assert len(client.get('/api/state',headers=a).json()['rows'])==3

def test_import_limits_and_workbook(client):
    h=token(client)
    assert upload(client,h,csv_sample(501)).status_code==400
    assert upload(client,h,b'x'*(demo.MAX_UPLOAD+1)).status_code==413
    assert upload(client,h,csv_sample(),filename='wrong.txt').status_code==400
    assert upload(client,h,mapping='[]').status_code==400
    assert upload(client,h,mapping='{"record_id":[] }').status_code==400
    assert upload(client,h,b'bad',filename='bad.xlsx').status_code==400
    raw=(demo.ROOT/'data/inventory_operations.xlsx').read_bytes()
    d=upload(client,h,raw,filename='sample.xlsx',sheet='Inventory').json();assert d['count']==100
    assert upload(client,h,raw,filename='sample.xlsx',sheet='Inventory',commit='true',confirmed='true').status_code==200
    renamed=csv_sample().replace(b'record_id,',b'Identifier,',1)
    assert 'record_id' in upload(client,h,renamed).json()['missing']
    assert upload(client,h,renamed,mapping='{"record_id":"Identifier"}',commit='true',confirmed='true').status_code==200

def test_approved_exports_are_private(client):
    a,b=token(client),token(client);assert upload(client,a,commit='true',confirmed='true').status_code==200
    r=execute(client,a).json();url='/api/run/'+r['id'];assert client.get(url+'/export/md',headers=a).status_code==400
    assert client.post(url+'/approve',headers=a,json={'revision':1,'confirm':True}).status_code==200
    for fmt,magic in [('pdf',b'%PDF'),('xlsx',b'PK'),('md',b'#')]:
        out=client.get(url+'/export/'+fmt,headers=a);assert out.status_code==200 and out.content.startswith(magic) and out.headers['cache-control']=='no-store'
        assert client.get(url+'/export/'+fmt,headers=b).status_code==404
        assert client.get(url+'/export/'+fmt).status_code==401
    assert client.post(url+'/note',headers=a,json={'revision':1,'summary':'Review the operational findings carefully.'}).status_code==200
    assert client.get(url+'/export/pdf',headers=a).status_code==400

def test_ai_live_and_fallback(client,monkeypatch):
    monkeypatch.setenv('PUBLIC_DEMO_AI_ENABLED','true');monkeypatch.setenv('GEMINI_API_KEY','test-only')
    class FakeGemini:
        def function_turn(self,contents,declarations):
            return {'role':'model','parts':[{'functionCall':{'name':d['name'],'args':{}}} for d in declarations]}
        def generate(self,system,payload):
            f=payload['findings'][0];return {'summary':'Stock and delivery findings require operational review.','priority_ids':[f['id']],'actions':[f['action']]}
    monkeypatch.setattr(demo,'Gemini',FakeGemini)
    h=token(client);assert client.get('/api/health').json()['ai_enabled']
    assert execute(client,h,live=True).status_code==400
    r=execute(client,h,live=True,confirm=True).json();assert r['requested_live']
    for i in range(100):
        state=client.get('/api/state',headers=h).json();r=state['runs'][0]
        if r['status']!='running':break
        time.sleep(.01)
    assert r['status']=='ready' and r['model_calls']==7 and r['note_mode']=='ai'
    class FailingGemini:
        def __init__(self):raise ProviderError('Gemini unavailable.')
    monkeypatch.setattr(demo,'Gemini',FailingGemini);demo.SESSIONS[h['X-Demo-Session']]['last_run']-=6
    r=execute(client,h,live=True,confirm=True).json()
    for i in range(100):
        r=client.get('/api/state',headers=h).json()['runs'][0]
        if r['status']!='running':break
        time.sleep(.01)
    assert r['status']=='ready' and r['model_calls']==0 and r['note_mode']=='local'
    assert any('Gemini unavailable' in e for e in r['errors'])
    demo.LIVE_STARTS.extend([time.monotonic()]*3);demo.SESSIONS[h['X-Demo-Session']]['last_run']-=6
    assert execute(client,h,live=True,confirm=True).status_code==429

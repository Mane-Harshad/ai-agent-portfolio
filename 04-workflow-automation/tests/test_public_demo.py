from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from backend import public_demo as demo
from deployment.build_snapshot import build

@pytest.fixture
def client():
    with demo.LOCK:demo.SESSIONS.clear();demo.GLOBAL.clear()
    with TestClient(demo.app) as c:yield c
    with demo.LOCK:demo.SESSIONS.clear();demo.GLOBAL.clear()

def token(client):return {'X-Demo-Session':client.post('/api/session',json={}).json()['token']}
def execute(client,h,**kw):return client.post('/api/run',headers=h,json={'config':demo.SNAPSHOT['runs'][0]['config'],'live':False,**kw})
def test_snapshot_is_genuine_and_approved():
    assert build()==demo.SNAPSHOT
    r=demo.SNAPSHOT['runs'][0];assert r['metrics']['exceptions']==46 and r['approved'] and r['model_calls']==7
    assert len(demo.ROWS)==100

def test_public_service_has_no_unrestricted_endpoints(client):
    assert client.get('/api/health').json()=={'status':'ready','mode':'public-demo','ai_enabled':False}
    assert client.post('/api/import',files={'file':('data.csv',b'a,b')}).status_code==404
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
    assert client.get(url+'/export/pdf',headers=a).status_code==403
    assert demo.SNAPSHOT==baseline

def test_rate_limit_and_expiry(client):
    h=token(client);assert execute(client,h).status_code==200;assert execute(client,h).status_code==429
    demo.SESSIONS[h['X-Demo-Session']]['last']-=demo.TTL+1
    assert client.get('/api/state',headers=h).status_code==401

def test_cap_and_session_token(client,monkeypatch):
    monkeypatch.setattr(demo,'MAX_SESSIONS',1);a=token(client)
    assert client.post('/api/session',json={}).status_code==503
    assert client.get('/api/state',headers={'X-Demo-Session':'invalid'}).status_code==401

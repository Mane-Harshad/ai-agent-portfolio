import time
from fastapi.testclient import TestClient
import pytest
from backend import public_demo as p

@pytest.fixture
def client(monkeypatch):
    p.SESSIONS.clear();p.HISTORY.clear();p.ACTIVE=False
    monkeypatch.setenv('PUBLIC_DEMO_AI_ENABLED','true');monkeypatch.setenv('GEMINI_API_KEY','test-only')
    with TestClient(p.app) as c:yield c
    p.SESSIONS.clear();p.HISTORY.clear()

def start(c):return {'X-Demo-Session':c.post('/api/session').json()['token']}
def get(c,h):return c.get('/api/state',headers=h).json()
def upload(c,h,text='Nice room.',rating=8):return c.post('/api/import',headers=h,files={'file':('example.csv',f'review_text,rating\n{text},{rating}\n','text/csv')})
def wait(c,h,r):
    assert r.status_code==200,r.text
    for _ in range(100):
        j=c.get('/api/jobs/'+r.json()['job_id'],headers=h).json()
        if j['status']!='running':return j
        time.sleep(.02)
    pytest.fail('Job did not finish')

def test_sample_session_and_isolation(client):
    a,b=start(client),start(client)
    assert get(client,a)['metrics']['total']==12
    assert get(client,a)['metrics']['analyzed']==12
    assert get(client,a)['property']=='Fictional hotel sample'
    assert upload(client,a).status_code==200
    assert get(client,a)['metrics']['total']==1
    assert get(client,b)['metrics']['total']==12
    assert client.get('/api/state').status_code==401
    assert client.get('/api/reviews/R001/approved',headers=b).status_code==409

def test_upload_limits_reset_privacy(client):
    h=start(client)
    assert client.post('/api/import',headers=h,files={'file':('a.xlsx',b'fake')}).status_code==400
    assert client.post('/api/import',headers=h,files={'file':('a.csv',b'x'*500001)}).status_code==413
    assert client.post('/api/import',headers=h,files={'file':('a.csv',b'x'*560000)}).status_code==413
    assert upload(client,h,'x'*1501).status_code==400
    assert upload(client,h,rating=99).status_code==400
    s=client.post('/api/reset-sample',headers=h).json();assert s['metrics']['analyzed']==0 and not s['privacy_confirmed']
    assert client.post('/api/analyse',headers=h).status_code==409

def test_approval_export_and_revision(client):
    h=start(client);r=get(client,h)['reviews'][0]
    assert client.get('/api/export',headers=h).status_code==409
    bad=client.put('/api/reviews/R001/draft',headers=h,json={'draft':'We will investigate the complaint.','revision':r['revision']});assert bad.status_code==422
    approved=client.post('/api/reviews/R001/decision',headers=h,json={'action':'approved','revision':r['revision']});assert approved.status_code==200
    assert client.get('/api/export',headers=h).status_code==200
    assert client.get('/api/reviews/R001/approved',headers=h).json()['draft']==r['draft']
    assert client.post('/api/reviews/R001/decision',headers=h,json={'action':'rejected','revision':r['revision']}).status_code==409
    new=client.put('/api/reviews/R001/draft',headers=h,json={'draft':'Thank you for your comments.','revision':r['revision']+1});assert new.status_code==200
    assert client.get('/api/export',headers=h).status_code==409
    assert len(client.get('/api/reviews/R001/history',headers=h).json())==2

class Fake:
    def generate(self,system,payload):
        from backend.prompts import ANALYSIS,DRAFT,INSIGHTS
        if system==ANALYSIS:return {'items':[{'id':r['id'],'sentiment':'positive','aspects':[{'theme':'Room comfort','sentiment':'positive','evidence':r['review_text']}]} for r in payload['reviews']]}
        if system==DRAFT:return {'items':[{'id':r['id'],'draft':'Thank you for sharing your experience.'} for r in payload['reviews']]}
        if system==INSIGHTS:return {'summary':'Guests appreciate room comfort.','strengths':[{'text':'Positive room comments.','review_ids':['R001']}],'improvements':[],'actions':[]}
        raise AssertionError('Unexpected prompt')

def test_live_pipeline_simulated(client,monkeypatch):
    monkeypatch.setattr(p,'PROVIDER',Fake());h=start(client);assert upload(client,h).status_code==200
    client.post('/api/privacy',headers=h,json={'confirmed':True})
    j=wait(client,h,client.post('/api/analyse',headers=h));assert j['status']=='completed' and j['result']['metrics']['analyzed']==1
    j=wait(client,h,client.post('/api/insights',headers=h));assert j['status']=='completed' and j['result']['insights']['strengths'][0]['review_ids']==['R001']
    j=wait(client,h,client.post('/api/drafts',headers=h,json={'review_id':None}));assert j['status']=='completed' and j['result']['reviews'][0]['status']=='pending'
    assert client.get('/api/export',headers=h).status_code==409

def test_failed_provider_and_limits(client,monkeypatch):
    class Bad:
        def generate(self,*args):return {'items':[]}
    monkeypatch.setattr(p,'PROVIDER',Bad());h=start(client);upload(client,h);client.post('/api/privacy',headers=h,json={'confirmed':True})
    j=wait(client,h,client.post('/api/analyse',headers=h));assert j['status']=='failed' and get(client,h)['metrics']['analyzed']==0
    monkeypatch.setattr(p,'AI_HOUR',1);assert client.post('/api/analyse',headers=h).status_code==429
    monkeypatch.setattr(p,'LIMIT',1);assert client.post('/api/session').status_code==503

def test_ai_disabled_and_expired(client,monkeypatch):
    h=start(client);upload(client,h);client.post('/api/privacy',headers=h,json={'confirmed':True});monkeypatch.setenv('PUBLIC_DEMO_AI_ENABLED','false')
    assert client.get('/api/health').json()['ai_enabled'] is False
    assert client.post('/api/analyse',headers=h).status_code==503
    p.SESSIONS[h['X-Demo-Session']]['seen']=time.monotonic()-p.TTL-1
    assert client.get('/api/state',headers=h).status_code==401

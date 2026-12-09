import time,copy
import pytest
from fastapi.testclient import TestClient
from backend import public_demo as demo,research

@pytest.fixture
def client(monkeypatch):
    with demo.LOCK:demo.SESSIONS.clear();demo.AI_HISTORY.clear();demo.ACTIVE=None;demo.PROVIDER=None
    monkeypatch.setenv('PUBLIC_DEMO_AI_ENABLED','true');monkeypatch.setenv('GEMINI_API_KEY','test-only')
    with TestClient(demo.app) as c:yield c

def session(c):return {'X-Demo-Session':c.post('/api/session').json()['token']}
def create(c,h):return c.post('/api/projects',headers=h,json=demo.RECORDED['scope']).json()
def post(c,h,p,action,**kwargs):return c.post(f'/api/projects/{p["id"]}/{action}',headers=h,json={'revision':p['revision'],'privacy_confirmed':True,**kwargs})
def wait(c,h,r):
    assert r.status_code==200,r.text
    for _ in range(100):
        j=c.get('/api/jobs/'+r.json()['job_id'],headers=h).json()
        if j['status']!='running':return j
        time.sleep(.01)
    raise AssertionError('Job timed out')

class Fake:
    def generate(self,prompt,payload):
        if prompt==research.EXTRACT_PROMPT:return {'evidence':copy.deepcopy(demo.RECORDED['evidence'])}
        if prompt==research.SYNTH_PROMPT:return {'selections':[{'evidence_id':c['evidence_ids'][0],'section':c['section'],'text':c['text']} for c in demo.RECORDED['claims'] if c['kind']!='derived']}
        return {'verdicts':[{'id':x['id'],'supported':True,'reason':'Test fixture'} for x in payload['claims']]}

def test_health_and_isolation(client):
    c=client;h=session(c);other=session(c);p=create(c,h)
    assert c.get('/api/health').json()['ai_enabled']
    assert c.get('/api/projects',headers=h).json()[1]==demo.RECORDED
    assert c.get('/api/projects/'+p['id'],headers=other).status_code==404
    assert c.get('/api/projects').status_code==401
    assert post(c,h,demo.RECORDED,'claims',claims=demo.RECORDED['claims']).status_code==403
    assert c.get('/api/projects/solar-market/export/pdf',headers=other).content.startswith(b'%PDF')

def test_upload_and_fetch_restriction(client):
    c=client;h=session(c);other=session(c)
    meta={'title':'Public sample','publisher':'Example','url':'https://example.org/sample','published':'2026'}
    r=c.post('/api/sources/upload',headers=h,data=meta,files={'file':('sample.txt',b'Capacity was 100 MW.','text/plain')});assert r.status_code==200,r.text
    assert r.json()['id'] not in [x['id'] for x in c.get('/api/sources',headers=other).json()]
    assert c.post('/api/sources',headers=h,json={**meta,'fetch':True}).status_code==400
    assert c.post('/api/sources/upload',headers=h,data=meta,files={'file':('too-large.txt',b'x'*1_100_001)}).status_code==413
    assert c.post('/api/sources',headers=h,json={**meta,'text':'x'*12001}).status_code==400

def test_pdf_upload(client):
    import fitz
    d=fitz.open();d.new_page().insert_text((50,50),'Capacity was 100 MW.');data=d.tobytes();d.close()
    r=client.post('/api/sources/upload',headers=session(client),data={'title':'Sample','publisher':'Example','url':'https://example.org/sample'},files={'file':('sample.pdf',data,'application/pdf')});assert r.status_code==200,r.text
    assert '100 MW' in r.json()['text']

def test_workflow_and_approval(client,monkeypatch):
    c=client;h=session(c);p=create(c,h);monkeypatch.setattr(demo,'PROVIDER',Fake())
    p=post(c,h,p,'sources',source_ids=[s['id'] for s in demo.RECORDED['sources']]).json()
    for step in ('extract','generate','verify'):
        j=wait(c,h,post(c,h,p,step));assert j['status']=='completed',j;p=j['result']
    assert all(v['status']=='supported' for v in p['verification'])
    path=f'/api/projects/{p["id"]}/export/'
    assert c.get(path+'pdf',headers=h).status_code==403
    p=post(c,h,p,'approve').json();assert p['approved'],p
    assert c.get(path+'pdf',headers=h).content.startswith(b'%PDF');assert c.get(path+'md',headers=h).status_code==200
    assert c.get(path+'pdf',headers=session(c)).status_code==404
    p=post(c,h,p,'claims',claims=p['claims']).json();assert not p['approved'];assert c.get(path+'pdf',headers=h).status_code==403

def test_ai_failure_does_not_mutate(client,monkeypatch):
    c=client;h=session(c);p=create(c,h);p=post(c,h,p,'sources',source_ids=[demo.RECORDED['sources'][0]['id']]).json()
    class Bad:
        def generate(self,*a):raise RuntimeError('provider failure')
    monkeypatch.setattr(demo,'PROVIDER',Bad());j=wait(c,h,post(c,h,p,'extract'));assert j['status']=='failed';assert c.get('/api/projects/'+p['id'],headers=h).json()==p
    monkeypatch.setenv('PUBLIC_DEMO_AI_ENABLED','false');assert post(c,h,p,'extract').status_code==503

def test_limits(client):
    h=session(client)
    for _ in range(3):assert 'id' in create(client,h)
    assert client.post('/api/projects',headers=h,json=demo.RECORDED['scope']).status_code==429
    for _ in range(demo.LIMIT-1):session(client)
    assert client.post('/api/session').status_code==503

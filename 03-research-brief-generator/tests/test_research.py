import json,copy,pytest,fitz
from fastapi.testclient import TestClient
from backend import core,research,store,export,main
from evaluation.build_cases import cases
from evaluation.evaluate import metrics
E={e['id']:e for e in research.EVIDENCE}; S={s['id']:s for s in research.SOURCES}

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('RESEARCH_DB',str(tmp_path/'test.sqlite3'));return TestClient(main.app)
class Mock:
    def generate(self,prompt,payload):
        if prompt==research.SYNTH_PROMPT:return {'selections':[{'evidence_id':i,'section':sec,'text':E[i]['excerpt'] if E[i]['kind']=='qualitative' else ''} for i,sec in [('E001','Market snapshot'),('E002','Growth'),('E005','Market snapshot'),('E010','Opportunities'),('E011','Risks'),('E007','Outlook')]]}
        if prompt==research.VERIFY_PROMPT:return {'verdicts':[{'id':r['id'],'supported':True,'reason':'Simulated test verdict'} for r in payload['claims']]}
        if prompt==research.EXTRACT_PROMPT:return {'evidence':research.EVIDENCE}
        raise AssertionError('Unexpected prompt')

def test_curated_evidence():
    assert all(core.validate_evidence(e,S) for e in E.values())
@pytest.mark.parametrize('case',[c for c in cases() if c['category']!='qualitative'],ids=lambda c:c['id'])
def test_deterministic_cases(case):assert (core.verify_claim(case['claim'],E)['status']=='matched')==case['expected']
def test_invalid_excerpt():
    e={**E['E001'],'excerpt':'invented 150.26 GW'}
    with pytest.raises(ValueError):core.validate_evidence(e,S)
def test_forecast_qualifier():assert core.verify_claim({**core.canonical(E['E007']),'qualifier':'exact'},E)['status']=='blocked'
def test_qualitative_numbers():assert core.verify_claim({**core.canonical(E['E010']),'text':'Demand increased 50%.'},E)['status']=='blocked'
def test_word_numbers():assert core.verify_claim({**core.canonical(E['E010']),'text':'Demand will triple.'},E)['status']=='blocked'
def test_calculation():assert core.derive('share',E['E002'],E['E001'])==('29.69','%')
def test_incompatible_calculation():
    with pytest.raises(ValueError):core.derive('growth',E['E001'],E['E002'])
@pytest.mark.parametrize('url',['http://localhost','https://127.0.0.1','https://www.iea.org@localhost','https://www.iea.org:444/','https://example.com'])
def test_url_restrictions(url):
    with pytest.raises(ValueError):research.public_url(url)
def test_unsafe_link():
    with pytest.raises(ValueError):research.safe_link('javascript:alert(1)')
def test_privacy_gate(client):
    p=client.get('/api/projects/solar-market').json();assert client.post('/api/projects/solar-market/generate',json={'revision':p['revision']}).status_code==400

def test_end_to_end(client,monkeypatch):
    monkeypatch.setattr(main,'ai',lambda:Mock()); base='/api/projects/solar-market';p=client.get(base).json()
    assert client.get(base+'/export/pdf').status_code==403
    def post(action,p,**kw):
        r=client.post(base+'/'+action,json={'revision':p['revision'],'privacy_confirmed':True,**kw});assert r.status_code==200,r.text;return r.json()
    p=post('generate',p);assert len(p['claims'])==6
    assert client.post(base+'/approve',json={'revision':p['revision'],'privacy_confirmed':True}).status_code==400
    p=post('verify',p);assert all(v['status']=='supported' for v in p['verification'])
    p=post('approve',p);assert p['approved'];r=client.get(base+'/export/pdf');assert r.status_code==200
    with fitz.open(stream=r.content,filetype='pdf') as d:
        assert len(d)==1;assert len(d[0].get_links())>=8;assert '150.26' in d[0].get_text();assert 'forecast' in d[0].get_text()
    assert '[1](' in client.get(base+'/export/md').text
    old=p;p=post('claims',p,claims=p['claims']);assert not p['approved'] and not p['verification']
    assert client.get(base+'/export/pdf').status_code==403
    assert client.post(base+'/verify',json={'revision':old['revision'],'privacy_confirmed':True}).status_code==409

def test_source_change_invalidates(client,monkeypatch):
    monkeypatch.setattr(main,'ai',lambda:Mock());base='/api/projects/solar-market';p=client.get(base).json();p=client.post(base+'/generate',json={'revision':p['revision'],'privacy_confirmed':True}).json();p=client.post(base+'/sources',json={'revision':p['revision'],'source_ids':['S001']}).json();assert not p['claims'] and not p['evidence'] and not p['approved']
def test_new_project(client):
    p=client.post('/api/projects',json={'topic':'EV','geography':'India','period':'2025','objective':'Overview','audience':'Analyst'}).json();assert p['id']!='solar-market' and p['sources']==[];assert len(client.get('/api/projects').json())==2

def test_verification_fail_closed():
    class Bad:
        def generate(self,*a):return {'verdicts':[]}
    with pytest.raises(ValueError):research.verify_ai(Bad(),[{'id':'C01'}])
def test_context_verification_blocks():
    class Reject:
        def generate(self,*a):return {'verdicts':[{'id':'C01','supported':False,'reason':'Contradicted'}]}
    p={'claims':[dict(core.canonical(E['E010']),text='Corporate procurement is prohibited in India.')],'evidence':research.EVIDENCE,'sources':research.SOURCES};assert research.verify(p,Reject())[0]['status']=='blocked'
def test_pdf_overflow():
    p=store.new_project({'topic':'Market'*16,'geography':'India','period':'FY 2025','objective':'Overview','audience':'Analysts'});p['sources']=copy.deepcopy(research.SOURCES);p['evidence']=copy.deepcopy(research.EVIDENCE);p['claims']=[core.canonical(E['E001'])]+[dict(core.canonical(E['E010']),text='Long contextual description of demand and market conditions. '*3) for _ in range(7)];p['verification']=[{'status':'supported'}]*8
    # Depending on text wrapping, a full one-page report or an explicit overflow rejection is valid.
    try:
        data=export.pdf(p)
    except ValueError as exc:assert 'one page' in str(exc)
    else:
        with fitz.open(stream=data,filetype='pdf') as d:assert len(d)==1

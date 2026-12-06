import copy,json,fitz
from backend import store,research,export,core

def approved():
    p=store.new_project(dict(topic='Solar market',geography='India',period='FY 2025-26',objective='Market overview',audience='Analysts'))
    p['sources']=copy.deepcopy(research.SOURCES);p['evidence']=copy.deepcopy(research.EVIDENCE)
    es={e['id']:e for e in p['evidence']}
    p['claims']=[core.canonical(es[i]) for i in ('E001','E002','E005','E007')];p['verification']=[{'status':'supported'} for c in p['claims']];p['approved']=True
    return p

def test_encoding_migration(tmp_path,monkeypatch):
    monkeypatch.setenv('RESEARCH_DB',str(tmp_path/'test.db'));p=approved();p['id']='solar-market';correct=p['sources'][1]['title'];p['sources'][1]['title']=correct.encode('utf-8').decode('cp1252')
    with store.db() as con:
        con.execute('UPDATE projects SET data=?,revision=? WHERE id=?',(json.dumps(p),p['revision'],p['id']));con.execute('UPDATE sources SET data=? WHERE id=?',(json.dumps(p['sources'][1]),'S002'))
    q=store.get(p['id']);assert q['sources'][1]['title']==correct;assert q['claims']==p['claims'] and q['verification']==p['verification'] and q['approved'];assert q['revision']==p['revision']+1;assert store.get(p['id'])==q;assert store.library()[1]['title']==correct

def test_cards_and_citations():
    p=approved();data=export.pdf(p)
    with fitz.open(stream=data,filetype='pdf') as d:
        assert len(d)==1;assert 'Approx. 172 GW' in d[0].get_text();assert len(d[0].get_links())>=9;assert 'over 350 GW' in d[0].get_text();assert 'â€' not in d[0].get_text()

def test_chart_requires_comparable_explicit_claims():
    p=approved();assert not export.chart_claims(p)
    e=next(e for e in p['evidence'] if e['id']=='E003');p['claims'].append(core.canonical(e));p['verification'].append({'status':'supported'})
    assert len(export.chart_claims(p))==2
    with fitz.open(stream=export.pdf(p),filetype='pdf') as d:
        assert len(d)==1;assert 'Historical comparison' in d[0].get_text();assert '23.83 GW' in d[0].get_text()

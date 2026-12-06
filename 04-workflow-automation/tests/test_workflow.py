import io,os,json,time
from pathlib import Path
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook,Workbook
from backend import store,export,agent
from backend.core import Config,read_sheet,FIELDS,digest
from backend.main import app
from backend.agent import run,Dispatcher,validate_note
from evaluation.evaluate import cases,local,row,C,FailingProvider,operations
ROOT=store.ROOT

@pytest.mark.parametrize('case',cases(),ids=lambda c:c['id'])
def test_evaluation_case(case):assert local([case])[0]['correct']

def test_sample_metrics():
    d=read_sheet((ROOT/'data/inventory_operations.xlsx').read_bytes(),'sample.xlsx');r=run(d['rows'],C);assert len(d['rows'])==100;assert r['metrics']['valid']==94;assert r['metrics']['exceptions']==46;assert r['metrics']['affected']==45

@pytest.mark.parametrize('name,raw',[('bad.exe',b'x'),('bad.xlsx',b'bad'),('empty.csv',b''),('duplicate.csv',b'a,a\n1,2'),('bad.csv',b'\xff\xff')])
def test_invalid_import(name,raw):
    with pytest.raises(ValueError):read_sheet(raw,name)

def test_mapping():
    import csv
    s=io.StringIO();w=csv.writer(s);w.writerow(['Alias']+FIELDS[1:]);w.writerow([row()[k] for k in FIELDS]);raw=s.getvalue().encode();assert read_sheet(raw,'a.csv')['missing']==['record_id'];assert len(read_sheet(raw,'a.csv',mapping={'record_id':'Alias'})['rows'])==1

def test_formula():
    w=Workbook();s=w.active;s.append(FIELDS);s.append([row(current_stock='=1+2')[k] for k in FIELDS]);b=io.BytesIO();w.save(b);w.close();r=run(read_sheet(b.getvalue(),'a.xlsx')['rows'],C);assert any(e['type']=='formula_cell' for e in r['exceptions']);assert r['metrics']['valid']==0

def test_no_order():
    r=run([row(purchase_order_id='',order_status='',expected_delivery='',ordered_quantity='',received_quantity='')],C);assert not r['exceptions']

def test_grace():
    r=run([row(expected_delivery='2026-12-06')],C.model_copy(update={'grace_days':1}));assert not r['exceptions']

class FakeGemini:
    def __init__(self):self.i=0;self.signature='fixture-signature';self.seen=False
    def function_turn(self,contents,declarations):
        if self.i:
            assert contents[1]['parts'][0]['thoughtSignature']==self.signature;assert contents[2]['parts'][0]['functionResponse'];self.seen=True
        self.i+=1;return {'role':'model','parts':[{'functionCall':{'name':x['name'],'args':{}},**({'thoughtSignature':self.signature} if i==0 else {})} for i,x in enumerate(declarations)]}
    def generate(self,sys,payload):return {'summary':'Stock requires replenishment review.','priority_ids':[payload['findings'][0]['id']],'actions':[payload['findings'][0]['action']]}
def test_native_dispatch():
    p=FakeGemini();r=run([row(current_stock='0')],C,p);assert p.seen;assert r['model_calls']==7;assert r['note_mode']=='ai';assert all(t['origin']=='model' for t in r['trace'])

def test_partial_model():
    class Partial(FakeGemini):
        def function_turn(self,*a):return {'role':'model','parts':[{'text':'Done'}]}
    r=run([row(current_stock='0')],C,Partial());assert r['model_calls']==0;assert r['metrics']['exceptions']==1;assert r['note_mode']=='ai';assert all(t['origin']=='controller' for t in r['trace'])

def test_invalid_note_fallback():
    class Bad(FakeGemini):
        def generate(self,*a):return {'summary':'There are 500 findings.','priority_ids':[],'actions':[]}
    r=run([row(current_stock='0')],C,Bad());assert r['note_mode']=='local';assert r['errors']

def test_scope():
    r=run([row(current_stock='0',expected_delivery='2026-12-01')],C.model_copy(update={'workflow':'inventory'}));assert [x['type'] for x in r['exceptions']]==['out_of_stock']

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'DB',tmp_path/'db.sqlite3')
    with TestClient(app) as c:yield c

def finished(c):
    q=c.post('/api/run',json={'config':C.model_dump(mode='json'),'live':False});assert q.status_code==200,q.text;id=q.json()['id']
    for _ in range(100):
        r=next(r for r in c.get('/api/state').json()['runs'] if r['id']==id)
        if r['status']!='running':assert r['status']=='ready',r;return r
        time.sleep(.03)
    raise AssertionError('Workflow did not finish')

def test_privacy(client):assert client.post('/api/run',json={'config':C.model_dump(mode='json'),'live':True}).status_code==400

def test_cross_origin(client):assert client.post('/api/run',headers={'origin':'https://example.org'},json={'config':C.model_dump(mode='json'),'live':False}).status_code==403

def test_approval_export_revision(client):
    r=finished(client);url='/api/run/'+r['id'];rev=r['revision'];assert client.get(url+'/export/pdf').status_code==400;assert client.post(url+'/approve',json={'revision':rev,'confirm':False}).status_code==400;assert client.post(url+'/approve',json={'revision':rev,'confirm':True}).status_code==200
    assert client.get(url+'/export/pdf').content.startswith(b'%PDF');data=client.get(url+'/export/xlsx').content;w=load_workbook(io.BytesIO(data));assert w.sheetnames==['Summary','Exceptions','Data quality','Rules','Execution history','Review history'];w.close();assert 'Operational snapshot' in client.get(url+'/export/md').text
    s=client.post(url+'/note',json={'revision':rev,'summary':'Review the operational issues with care.'});assert s.status_code==200;assert not s.json()['approved'];assert client.get(url+'/export/pdf').status_code==400;assert client.post(url+'/approve',json={'revision':rev,'confirm':True}).status_code==409

def test_disposition(client):
    r=finished(client);url=f"/api/run/{r['id']}/exception/{r['exceptions'][0]['id']}";assert client.post(url,json={'revision':r['revision'],'status':'Resolved'}).status_code==400;s=client.post(url,json={'revision':r['revision'],'status':'Resolved','reason':'Checked source record.'});assert s.status_code==200;assert s.json()['exceptions'][0]['status']=='Resolved';assert s.json()['metrics']==r['metrics']

def test_import_preview_and_commit(client):
    raw=(ROOT/'data/inventory_operations.xlsx').read_bytes();files={'file':('example.xlsx',raw)};s=client.post('/api/import',files=files);assert s.status_code==200 and s.json()['count']==100;assert client.post('/api/import',files=files,data={'commit':'true'}).status_code==400;assert client.post('/api/import',files=files,data={'commit':'true','confirmed':'true'}).status_code==200;assert not client.get('/api/state').json()['dataset']['synthetic']

def test_export_formula_guard():
    assert export.safe(' =cmd')=="' =cmd";assert export.safe('@SUM(A1)')=="'@SUM(A1)";assert export.safe(12)==12

import io
from copy import deepcopy
from openpyxl import load_workbook
from backend import export,store
from test_workflow import client,finished

def test_snapshot_records_do_not_follow_active_collection(client):
    r=finished(client);url=f"/api/run/{r['id']}/records"
    old=client.get(url).json();assert len(old['rows'])==100
    d=store.get('dataset');d['rows'][0]['product_name']='Changed active record';d['rows'].pop();store.put('dataset',d)
    saved=client.get(url+'?row=2').json();assert saved['rows'][0]['product_name']==old['rows'][0]['product_name'];assert len(client.get(url).json()['rows'])==100
    assert client.get(url+'?row=99999').status_code==404
    assert 'rows' not in client.get('/api/state').json()['runs'][0]

def test_export_summary_and_approval_preserved(client):
    r=finished(client);url=f"/api/run/{r['id']}";assert client.post(url+'/approve',json={'revision':r['revision'],'confirm':True}).status_code==200
    before=deepcopy(store.find_run(r['id']));w=load_workbook(io.BytesIO(client.get(url+'/export/xlsx').content));s=dict(w['Summary'].values)
    assert s['Severity: Critical']==6 and s['Severity: High']==22 and s['Category: Inventory']==20
    assert s['Open order records']==90 and s['Total exceptions']==46 and s['Inventory value (input currency)']==252383.71
    assert '5 selected of 46' in s['Priority finding coverage'];assert w['Exceptions'].max_row==47;w.close()
    md=client.get(url+'/export/md').text;assert 'SKU001' in md and '5 selected of 46' in md and '7 December 2026' in md
    assert client.get(url+'/export/pdf').content.startswith(b'%PDF');assert store.find_run(r['id'])==before

def test_human_edited_note_requires_new_approval(client):
    r=finished(client);url=f"/api/run/{r['id']}";assert client.post(url+'/approve',json={'revision':r['revision'],'confirm':True}).status_code==200
    edit=client.post(url+'/note',json={'revision':r['revision'],'summary':'Stock depletion and overdue deliveries require priority review.'}).json();assert edit['note_edited'] and not edit['approved'];assert client.get(url+'/export/pdf').status_code==400
    assert client.post(url+'/approve',json={'revision':edit['revision'],'confirm':True}).status_code==200
    assert 'Human-edited local status note' in client.get(url+'/export/md').text

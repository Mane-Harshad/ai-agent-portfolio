import sqlite3,json,os,uuid,threading
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from .core import read_sheet,digest
ROOT=Path(__file__).resolve().parents[1]
DB=Path(os.getenv('WORKFLOW_DB_PATH',str(ROOT/'data/runtime/workflow.sqlite3')))
LOCK=threading.RLock()
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(DB,timeout=15);db.execute('CREATE TABLE IF NOT EXISTS state (id TEXT PRIMARY KEY, payload TEXT NOT NULL)');return db

def get(key):
    with closing(connect()) as db:
        row=db.execute('SELECT payload FROM state WHERE id=?',(key,)).fetchone();return json.loads(row[0]) if row else None

def put(key,value):
    with closing(connect()) as db,db:db.execute('INSERT OR REPLACE INTO state VALUES (?,?)',(key,json.dumps(value,ensure_ascii=False)))

def init():
    with LOCK:
        if get('dataset') is None:
            d=read_sheet((ROOT/'data/inventory_operations.xlsx').read_bytes(),'inventory_operations.xlsx','Inventory');d['synthetic']=True;d['confirmed']=False;d['fingerprint']=digest(d['rows']);put('dataset',d)
        if get('runs') is None:put('runs',[])
        runs=get('runs')
        for r in runs:
            if r['status']=='running':r['status']='interrupted';r['errors']=['Previous execution was interrupted; retry to resume completed tool stages.']
        put('runs',runs)

def save_run(r):
    with LOCK:
        runs=get('runs') or []; runs=[r]+[x for x in runs if x['id']!=r['id']];put('runs',runs)

def find_run(id):
    r=next((x for x in get('runs') or [] if x['id']==id),None)
    if not r:raise ValueError('Workflow run not found.')
    return r

def new_run(d,c):return {'id':uuid.uuid4().hex[:12],'dataset':d['filename'],'synthetic':d['synthetic'],'fingerprint':d['fingerprint'],'rows':d['rows'],'config':c.model_dump(mode='json'),'created':now(),'status':'running','trace':[],'errors':[],'cache':{},'revision':1,'approved':False,'history':[]}

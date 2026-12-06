import sqlite3,json,os,uuid,copy
from datetime import datetime,timezone
from .research import ROOT,SOURCES,EVIDENCE

def db():
    path=os.getenv('RESEARCH_DB',str(ROOT/'data/runtime/research.sqlite3'))
    from pathlib import Path
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(path,timeout=10); con.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, data TEXT NOT NULL, revision INTEGER NOT NULL)'); con.execute('CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,data TEXT NOT NULL)'); con.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT)')
    if not con.execute("SELECT 1 FROM meta WHERE key='seeded'").fetchone():
        for s in SOURCES: con.execute('INSERT OR IGNORE INTO sources VALUES (?,?)',(s['id'],json.dumps(s)))
        p=new_project({'topic':'Solar energy market','geography':'India','period':'FY 2025-26 and outlook','objective':'Market overview','audience':'Business professionals'},'solar-market'); p['sources']=copy.deepcopy(SOURCES); p['evidence']=copy.deepcopy(EVIDENCE); p['history']=[event('Curated source summaries and evidence prepared')]
        con.execute('INSERT OR IGNORE INTO projects VALUES (?,?,?)',(p['id'],json.dumps(p),1)); con.execute("INSERT OR IGNORE INTO meta VALUES ('seeded','yes')"); con.commit()
    repair_seed_title(con)
    return con

def repair_seed_title(con):
    """Repair only the known Windows decoding error in the original curated title.
    Source text, claims, verification and approval are unchanged.
    """
    source=next(s for s in SOURCES if s['id']=='S002')
    correct=source['title']; broken=correct.encode('utf-8').decode('cp1252')
    def fix(s):
        if s.get('id')=='S002' and s.get('url')==source['url'] and s.get('title')==broken:
            s['title']=correct
            return True
        return False
    with con:
        row=con.execute("SELECT data FROM sources WHERE id='S002'").fetchone()
        if row:
            item=json.loads(row[0])
            if fix(item):con.execute('UPDATE sources SET data=? WHERE id=? AND data=?',(json.dumps(item),'S002',row[0]))
        for id,data,revision in con.execute('SELECT id,data,revision FROM projects').fetchall():
            project=json.loads(data)
            if any([fix(s) for s in project.get('sources',[])]):
                project['revision']=revision+1
                con.execute('UPDATE projects SET data=?,revision=? WHERE id=? AND revision=?',(json.dumps(project),revision+1,id,revision))

def event(text): return {'event':text,'at':datetime.now(timezone.utc).isoformat(timespec='seconds')}
def new_project(scope,id=None): return {'id':id or uuid.uuid4().hex[:12],'scope':scope,'sources':[],'evidence':[],'claims':[],'verification':[],'approved':False,'history':[event('Research created')],'revision':1}
def get(id):
    with db() as con: row=con.execute('SELECT data,revision FROM projects WHERE id=?',(id,)).fetchone()
    if not row: raise KeyError('Research project not found')
    p=json.loads(row[0]); p['revision']=row[1]; return p

def list_projects():
    with db() as con: return [dict(json.loads(d),revision=r) for d,r in con.execute('SELECT data,revision FROM projects ORDER BY rowid DESC')]
def create(scope):
    p=new_project(scope)
    with db() as con: con.execute('INSERT INTO projects VALUES (?,?,?)',(p['id'],json.dumps(p),1))
    return p

def save(p,expected):
    with db() as con:
        p['revision']=expected+1
        if con.execute('UPDATE projects SET data=?, revision=? WHERE id=? AND revision=?',(json.dumps(p),p['revision'],p['id'],expected)).rowcount!=1: raise RuntimeError('Research changed. Reload and try again.')
    return p

def library():
    with db() as con: return [json.loads(r[0]) for r in con.execute('SELECT data FROM sources ORDER BY rowid')]
def add_source(s):
    with db() as con: con.execute('INSERT OR IGNORE INTO sources VALUES (?,?)',(s['id'],json.dumps(s)))
    return s

def invalidate(p,action,clear_claims=False):
    p['approved']=False;p['verification']=[]
    if clear_claims:p['claims']=[]
    p['history'].append(event(action))

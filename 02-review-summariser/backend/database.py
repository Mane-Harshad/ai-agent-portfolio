import sqlite3,json,os,time
from pathlib import Path
from contextlib import contextmanager
from .preprocessing import fingerprint,parse_csv
ROOT=Path(__file__).resolve().parents[1]
def path():return Path(os.getenv('REVIEW_DB',str(ROOT/'data/runtime/reviews.sqlite3')))
@contextmanager
def db():
    p=path();p.parent.mkdir(parents=True,exist_ok=True);c=sqlite3.connect(p,timeout=30);c.row_factory=sqlite3.Row
    try:
        c.executescript('''CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, data TEXT NOT NULL, analysis TEXT, draft TEXT, status TEXT DEFAULT 'not drafted', revision INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT); CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, review_id TEXT, action TEXT, revision INTEGER, at TEXT DEFAULT CURRENT_TIMESTAMP);''')
        yield c;c.commit()
    except Exception:c.rollback();raise
    finally:c.close()
def getmeta(c,k,default=None):
    r=c.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone();return json.loads(r[0]) if r else default
def setmeta(c,k,v):c.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
def unpack(r):return {**json.loads(r['data']),'analysis':json.loads(r['analysis']) if r['analysis'] else None,'draft':r['draft'],'status':r['status'],'revision':r['revision']}
def rows(c):return [unpack(r) for r in c.execute('SELECT * FROM reviews ORDER BY CAST(substr(id,2) AS INTEGER)')]
def replace(c,records):
    c.execute('DELETE FROM reviews');c.execute('DELETE FROM history');c.execute('DELETE FROM meta')
    c.executemany('INSERT INTO reviews(id,data) VALUES(?,?)',[(r['id'],json.dumps(r,ensure_ascii=False)) for r in records]);setmeta(c,'fingerprint',fingerprint(records));setmeta(c,'privacy_confirmed',False)
def load_sample(c):
    file=ROOT/'data/reviews.csv'
    if not getmeta(c,'fingerprint') and file.exists():replace(c,parse_csv(file.read_bytes()))
def history(c,rid,action,revision):c.execute('INSERT INTO history(review_id,action,revision) VALUES(?,?,?)',(rid,action,revision))

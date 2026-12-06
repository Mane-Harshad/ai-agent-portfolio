"""Read an explicit manifest and heading-delimited, reviewed Markdown snapshots."""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def load_documents(root=ROOT/'data'):
    docs=json.loads((root/'sources.json').read_text(encoding='utf-8'))
    seen=set()
    for doc in docs:
        path=(root/'documents'/doc['file']).resolve()
        if not path.is_relative_to((root/'documents').resolve()): raise ValueError('Invalid manifest path')
        raw=path.read_text(encoding='utf-8')
        parts=re.split(r'^## (D\d+\.\d+) \| (.+)$',raw,flags=re.M)
        sections=[]
        for i in range(1,len(parts),3):
            sid,heading,body=parts[i:i+3]; body=body.strip()
            if sid in seen or not sid.startswith(doc['id']+'.') or not body: raise ValueError('Invalid passage: '+sid)
            if len(body)>2500: raise ValueError('Split long passage: '+sid)
            seen.add(sid); sections.append({'id':sid,'heading':heading,'text':body})
        if not sections: raise ValueError('No chunks in '+doc['id'])
        doc['sections']=sections
    return docs

def flatten(docs):
    return [{**s,'source':d['title'],'url':d['url'],'accessed':d['accessed']} for d in docs for s in d['sections']]

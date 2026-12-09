"""Build the immutable public snapshot from the bundled synthetic workbook and approved result."""
import json
from pathlib import Path
from backend.core import read_sheet, validate, digest, FIELDS, RULES
from backend.export import guard
ROOT=Path(__file__).resolve().parents[1]
def build():
    p=json.loads((ROOT/'evaluation/product_results.json').read_text(encoding='utf-8'))
    d=read_sheet((ROOT/'data/inventory_operations.xlsx').read_bytes(),'inventory_operations.xlsx','Inventory')
    guard(p)
    if not p['synthetic'] or p['rows']!=d['rows'] or p['fingerprint']!=digest(d['rows']):
        raise ValueError('Public snapshot must match the bundled synthetic sample.')
    _,errors=validate(d['rows']);bad={e['row'] for e in errors}
    state={'dataset':{**{k:v for k,v in d.items() if k not in ('rows','preview')},'synthetic':True,'confirmed':False,'fingerprint':p['fingerprint']},'rows':[{**r,'valid':r['row'] not in bad} for r in d['rows']], 'validation':errors,'runs':[{k:v for k,v in p.items() if k not in ('rows','cache')}], 'fields':FIELDS,'rules':RULES}
    return state
if __name__=='__main__':
    (ROOT/'deployment/snapshot.json').write_text(json.dumps(build(),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')

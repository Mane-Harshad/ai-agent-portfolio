"""Fixed source-derived and intentionally mutated claims; labels are not passed to the provider."""
from copy import deepcopy
from backend.research import EVIDENCE,ROOT
from backend.core import canonical,derive
import json
E={e['id']:e for e in EVIDENCE}
def cases():
    rows=[]
    def add(cat,eid,expected=True,**changes):
        c=canonical(E[eid]);c.update(changes);rows.append(dict(id=f'T{len(rows)+1:02}',category=cat,expected=expected,claim=c))
    for e in ['E001','E002','E003','E004','E005','E006','E007','E010']:add('supported',e)
    for e,v in [('E001','160.26'),('E002','46.61'),('E005','200'),('E007','530')]:add('value',e,False,value=v)
    for e,u in [('E001','MW'),('E002','TWh'),('E005','USD')]:add('unit',e,False,unit=u)
    for e,p in [('E001','March 2025'),('E002','FY 2024-25'),('E007','2026')]:add('period',e,False,period=p)
    for e,ids in [('E001',['E999']),('E002',[]),('E007',['E001']),('E005',['E005','E001'])]:add('citation',e,False,evidence_ids=ids)
    add('forecast', 'E007',False,kind='historical');add('forecast','E008',False,qualifier='exact');add('forecast','E005',False,kind='forecast')
    for op,a,b in [('share','E002','E001'),('growth','E002','E003'),('difference','E001','E004')]:
        x,y=E[a],E[b];v,u=derive(op,x,y);c=dict(section='Growth',metric=f'{op.title()}: {x["metric"]} / {y["metric"]}',value=str(float(v)+5),unit=u,period=f'{x["period"]} / {y["period"]}',geography=x['geography'],kind='derived',qualifier='exact',evidence_ids=[a,b],operation=op,text='');rows.append(dict(id=f'T{len(rows)+1:02}',category='calculation',expected=False,claim=c))
    add('qualitative','E010',False,text='Corporate procurement is prohibited in India.');add('qualitative','E011',False,text='The electricity grid requires no further investment or storage.')
    return rows
if __name__=='__main__':(ROOT/'evaluation/test_cases.json').write_text(json.dumps(cases(),indent=2),encoding='utf-8')

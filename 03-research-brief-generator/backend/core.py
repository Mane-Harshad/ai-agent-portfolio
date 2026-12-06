"""Evidence and claim contracts. Numbers in exported claims are rendered from validated fields."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

class Evidence(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str; source_id:str; metric:str=Field(min_length=1,max_length=120)
    value:str=''; unit:str=''; period:str=Field(min_length=1,max_length=70); geography:str=Field(min_length=1,max_length=70)
    kind:Literal['historical','forecast','qualitative']; qualifier:Literal['exact','approximate','over','under']='exact'
    excerpt:str=Field(min_length=5,max_length=1200)

class Claim(BaseModel):
    model_config=ConfigDict(extra='forbid')
    section:Literal['Market snapshot','Growth','Opportunities','Risks','Outlook']
    metric:str=Field(min_length=1,max_length=120); value:str=''; unit:str=''; period:str=''; geography:str=''
    kind:Literal['historical','forecast','qualitative','derived']; qualifier:Literal['exact','approximate','over','under']='exact'
    evidence_ids:list[str]=Field(min_length=1,max_length=3)
    text:str=Field(default='',max_length=230)
    operation:Literal['','share','growth','difference']=''

NUM=re.compile(r'(?<!\w)[+-]?\d+(?:\.\d+)?')
WORDS=re.compile(r'\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|trillion|half|quarter|double|triple|twice|percent|percentage)\b',re.I)
def decimal(v):
    d=Decimal(str(v));
    if not d.is_finite() or abs(d)>Decimal('1e18'): raise ValueError('Invalid number')
    return d

def validate_evidence(e, sources):
    e=Evidence.model_validate(e).model_dump(); s=sources.get(e['source_id'])
    if not s or e['excerpt'] not in s['text']: raise ValueError('Evidence excerpt does not match source snapshot')
    if e['kind']!='qualitative':
        d=decimal(e['value']); matches=[]
        for v in NUM.findall(e['excerpt'].replace(',','')):
            try: matches.append(decimal(v))
            except Exception: pass
        if d not in matches or not e['unit'] or e['unit'].casefold() not in e['excerpt'].casefold(): raise ValueError('Figure or unit not found in evidence excerpt')
    elif e['value'] or e['unit']: raise ValueError('Qualitative evidence must not contain numeric fields')
    return e

def derive(op, a,b):
    if a['kind']!='historical' or b['kind']!='historical' or a['qualifier']!='exact' or b['qualifier']!='exact' or a['unit']!=b['unit'] or a['geography']!=b['geography']: raise ValueError('Incompatible calculation inputs')
    x,y=decimal(a['value']),decimal(b['value'])
    if op=='growth' and a['metric']!=b['metric']: raise ValueError('Growth requires identical metrics')
    if op=='share' and (x<0 or y<=0 or x>y): raise ValueError('Invalid share')
    if op=='difference' and a['metric']!=b['metric']: raise ValueError('Difference requires identical metrics')
    result={'share':lambda:x/y*100,'growth':lambda:(x-y)/y*100,'difference':lambda:x-y}[op]()
    return str(result.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)), a['unit'] if op=='difference' else '%'

def canonical(e, section='Market snapshot'):
    return dict(section=section, metric=e['metric'],value=e['value'],unit=e['unit'],period=e['period'],geography=e['geography'],kind=e['kind'],qualifier=e['qualifier'],evidence_ids=[e['id']],text=e['excerpt'] if e['kind']=='qualitative' else '',operation='')

def verify_claim(raw,evidence):
    try:
        c=Claim.model_validate(raw).model_dump(); ids=c['evidence_ids']; es=[evidence[i] for i in ids]
        if len(set(ids))!=len(ids): raise ValueError('Duplicate evidence references')
        if c['kind']=='derived':
            if len(es)!=2 or not c['operation'] or c['text']: raise ValueError('Calculation requires two inputs and no free text')
            a,b=es; val,unit=derive(c['operation'],a,b)
            if decimal(c['value'])!=decimal(val) or c['unit']!=unit or c['qualifier']!='exact' or c['geography']!=a['geography'] or c['period']!=f"{a['period']} / {b['period']}" or c['metric']!=f"{c['operation'].title()}: {a['metric']} / {b['metric']}": raise ValueError('Calculated figure, label or scope differs from the inputs')
        elif c['kind']=='qualitative':
            if any(c[k] for k in ('value','unit','operation')) or not c['text'].strip() or NUM.search(c['text']) or WORDS.search(c['text']): raise ValueError('Qualitative prose must not introduce numerical claims')
            if any(e['kind']!='qualitative' for e in es): raise ValueError('Qualitative claim needs qualitative evidence')
            if c['metric']!=es[0]['metric'] or c['geography']!=es[0]['geography'] or c['period']!=es[0]['period'] or c['qualifier']!='exact': raise ValueError('Claim context mismatch')
        else:
            if len(es)!=1 or c['text'] or c['operation']: raise ValueError('Numeric claim requires one evidence record and no free text')
            e=es[0]
            for k in ('metric','unit','period','geography','kind','qualifier'):
                if c[k]!=e[k]: raise ValueError(f'{k} differs from source evidence')
            if decimal(c['value'])!=decimal(e['value']): raise ValueError('Value differs from source evidence')
        return {'status':'matched','reason':'Structured fields match evidence; contextual review still required.'}
    except (ValueError,KeyError,InvalidOperation,ArithmeticError,TypeError) as exc:
        return {'status':'blocked','reason':str(exc)[:240]}

def claim_text(c):
    if c['kind']=='qualitative': return c['text']
    q={'exact':'','approximate':'approximately ','over':'over ','under':'under '}[c['qualifier']]
    if c['kind']=='derived': return f"{c['metric']}: {c['value']} {c['unit']} ({c['period']}; {c['geography']})."
    kind=' (forecast)' if c['kind']=='forecast' else ''
    return f"{c['metric']}: {q}{c['value']} {c['unit']} — {c['geography']}, {c['period']}{kind}."

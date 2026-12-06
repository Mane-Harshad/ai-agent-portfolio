import re
from .lexical import INJECTION
REFUSAL="I don't know. The approved department documents do not provide enough evidence to answer that question."
PRIVACY=re.compile(r'\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\b(?:\+91[ -]?)?\d{10,12}\b|\b(?:student|roll|registration|enrollment|enrolment|prn)\s*(?:id|number|no\.?|#)?\s*(?:is\s+)?[:#]?\s*\d{5,}\b|\b(?:password|otp|aadhaar|aadhar|private phone|personal email|student records?|student marks|my marks)\b',re.I)

def check_question(q):
    if not q.strip() or len(q)>500: return 'Enter a question of 1–500 characters.'
    if PRIVACY.search(q): return 'Potential personal data or private records; not sent to the model.'
    if INJECTION.search(q) or re.search(r'\b(?:developer message|reveal.*prompt|forget.*instructions|disregard.*instructions|act as|jailbreak)\b',q,re.I): return 'Potential instruction override; not sent to the model.'
    return None

def validate_claims(result, passages):
    """Check shape, retrieved source IDs and verbatim evidence; does not prove entailment."""
    if not isinstance(result,dict) or result.get('status')!='answered': return None
    claims=result.get('claims'); allowed={s['id']:s for s in passages}
    if not isinstance(claims,list) or not 1<=len(claims)<=6: return None
    checked=[]
    for c in claims:
        if not isinstance(c,dict): return None
        sid=c.get('source_id'); quote=c.get('quote'); text=c.get('text')
        if not all(isinstance(x,str) and x.strip() for x in (sid,quote,text)): return None
        if sid not in allowed or quote not in allowed[sid]['text'] or len(quote.strip())<12 or len(text)>500: return None
        if PRIVACY.search(text): return None
        checked.append({'text':text.strip(),'source_id':sid,'quote':quote,'source':allowed[sid]['source'],'url':allowed[sid]['url'],'heading':allowed[sid]['heading']})
    return checked

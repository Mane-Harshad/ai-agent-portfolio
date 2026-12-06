from .prompts import THEMES,SENTIMENTS,ANALYSIS,BASIC,DRAFT,INSIGHTS,REFERENCE
from .preprocessing import sanitize
from collections import Counter,defaultdict
import re

def payload(rows): return {'themes':THEMES,'sentiments':SENTIMENTS,'reviews':[{'id':r['id'],'review_text':r['review_text'],'rating':r['rating'],'rating_scale':r['rating_scale']} for r in rows]}
def match_items(result, rows):
    if not isinstance(result,dict) or not isinstance(result.get('items'),list): raise ValueError('Invalid response structure.')
    items=result['items']; ids=[x.get('id') for x in items if isinstance(x,dict)]
    if len(ids)!=len(items) or len(ids)!=len(set(ids)) or set(ids)!={r['id'] for r in rows}: raise ValueError('Response IDs do not match the requested batch.')
    return {x['id']:x for x in items}
def classify(provider,rows,basic=False):
    items=match_items(provider.generate(BASIC if basic else ANALYSIS,payload(rows)),rows); out={}
    for row in rows:
        item=items[row['id']]; sentiment=item.get('sentiment'); aspects=item.get('aspects')
        if sentiment not in SENTIMENTS or not isinstance(aspects,list) or len(aspects)>25: raise ValueError('Invalid sentiment or aspect list.')
        clean=[]; seen=set()
        for a in aspects:
            if not isinstance(a,dict): raise ValueError('Invalid aspect.')
            theme,s,q=a.get('theme'),a.get('sentiment'),a.get('evidence')
            if theme not in THEMES or s not in SENTIMENTS[:3] or not isinstance(q,str) or not q.strip() or q not in row['review_text']: raise ValueError('Invalid label or evidence excerpt not found in review.')
            k=(theme,s,q)
            if k not in seen: seen.add(k); clean.append({'theme':theme,'sentiment':s,'evidence':q})
        if not clean and not basic: raise ValueError('Missing supporting aspects.')
        out[row['id']]={'sentiment':sentiment,'aspects':clean}
    return out

def references(provider,rows):
    items=match_items(provider.generate(REFERENCE,payload(rows)),rows); out={}
    for id,item in items.items():
        ts=item.get('themes'); s=item.get('sentiment')
        if s not in SENTIMENTS or not isinstance(ts,list) or any(t not in THEMES for t in ts): raise ValueError('Invalid reference label.')
        out[id]={'sentiment':s,'themes':sorted(set(ts)),'annotation':'AI-assisted; human verification pending'}
    return out

def validate_draft(text):
    if not isinstance(text,str) or not text.strip() or len(text)>1600: raise ValueError('Draft must contain 1–1600 characters.')
    if sanitize(text)!= ' '.join(text.split()): raise ValueError('Draft contains possible identifying or contact information.')
    if re.search(r'(?i)\b(?:we (?:will|guarantee|promise|have already)|(?:full|partial) refund|complimentary (?:stay|upgrade)|free (?:night|stay)|compensation|we have (?:fixed|resolved|refunded))\b',text): raise ValueError('Draft may contain an unsupported promise. Revise before approval.')
    # Conservative lexical check: no implied operational action or promises.
    if re.search(r'(?i)\b(?:will\s+(?:be\s+)?(?:shared|forwarded|passed|addressed|investigated|reviewed|escalated|look(?:ed)?\s+into|address|investigate|review|share|forward|ensure|follow\s+up|take\s+action)|(?:we|our\s+team)\s+(?:(?:are|have\s+been)\s+)?(?:looking\s+into|investigating|addressing|working\s+on|following\s+up)|as\s+we\s+(?:look\s+into|investigate|address|review)|(?:have|has)\s+been\s+(?:shared|forwarded|escalated|investigated|addressed)|(?:we\s+)?(?:shall|intend\s+to|plan\s+to)\s+(?:address|investigate|review|share|forward|resolve))\b', text):
        raise ValueError('Draft implies an unverified operational action. Acknowledge feedback without promising action.')
    return text.strip()
def drafts(provider,rows):
    items=match_items(provider.generate(DRAFT,payload(rows)),rows)
    return {id:validate_draft(x.get('draft')) for id,x in items.items()}

def aggregate(rows):
    analyzed=[r for r in rows if r.get('analysis')]; counts=Counter(r['analysis']['sentiment'] for r in analyzed); themes=defaultdict(lambda:{'count':0,'positive':0,'negative':0,'neutral':0,'review_ids':[],'examples':[]});
    for r in analyzed:
        grouped=defaultdict(list)
        for a in r['analysis']['aspects']: grouped[a['theme']].append(a)
        for theme,aspects in grouped.items():
            t=themes[theme]; t['count']+=1; t['review_ids'].append(r['id'])
            for s in {a['sentiment'] for a in aspects}: t[s]+=1
            for a in aspects:
                if len(t['examples'])<12: t['examples'].append({'id':r['id'],**a})
    return {'total':len(rows),'analyzed':len(analyzed),'rating':round(sum(r['rating'] for r in rows)/len(rows),2) if rows else None,'scale':rows[0]['rating_scale'] if rows else 10,'sentiments':{s:counts[s] for s in SENTIMENTS},'themes':[{'theme':k,**v} for k,v in sorted(themes.items(),key=lambda kv:(-kv[1]['count'],kv[0]))],'statuses':dict(Counter(r.get('status','not drafted') for r in rows))}

def insights(provider,rows):
    a=aggregate(rows)
    if not a['analyzed']: raise ValueError('Analyze reviews first.')
    allowed={e['id'] for t in a['themes'] for e in t['examples']}
    result=provider.generate(INSIGHTS,a)
    if not isinstance(result.get('summary'),str) or not result['summary'].strip() or len(result['summary'])>1800 or re.search(r'\d',result['summary']): raise ValueError('Invalid summary or unsupported numeric claim.')
    out={'summary':result['summary']}
    for k in ('strengths','improvements','actions'):
        items=result.get(k)
        if not isinstance(items,list) or len(items)>3: raise ValueError('Invalid insight list.')
        out[k]=[]
        for x in items:
            if not isinstance(x,dict) or not isinstance(x.get('text'),str) or not x['text'].strip() or len(x['text'])>600 or re.search(r'\d',x['text']): raise ValueError('Invalid insight text.')
            ids=x.get('review_ids')
            if not isinstance(ids,list) or not ids or any(not isinstance(i,str) or i not in allowed for i in ids): raise ValueError('Insight references unknown evidence.')
            out[k].append({'text':x['text'],'review_ids':list(dict.fromkeys(ids))})
    return out

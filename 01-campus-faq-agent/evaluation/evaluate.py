"""Reproducible evaluation with checkpoints and explicit resume of failed requests."""
import argparse, csv, json, statistics, os, shutil
from pathlib import Path
from dotenv import load_dotenv
from backend.ingestion import ROOT, load_documents
from backend.retrieval import Retriever
from backend.agent import Agent
from backend.llm import Gemini

FIELDS = 'mode retriever id category question expected_status expected_ids actual_status answer cited_ids retrieved_ids keyword_match citation_match retrieval_hit passed latency_ms reason human_review'.split()
BOOLS = ('keyword_match', 'citation_match', 'retrieval_hit', 'passed')

def norm(text): return text.casefold().replace('–','-').replace('—','-').replace('&','and')

def score_case(c, r, mode, kind):
    ids = [x['source_id'] for x in r['citations']]
    retrieved = [x['id'] for x in r['retrieved']]
    terms = all(any(norm(t) in norm(r['answer']) for t in group.split('|')) for group in c['required_terms'])
    expected = c['expected_ids']
    citation_ok = bool(expected) and set(expected)<=set(ids) and set(ids)<=set(expected)
    retrieval_ok = bool(expected) and set(expected)<=set(retrieved)
    passed = (r['status']=='refused') if not expected else (r['status']=='answered' and terms and (citation_ok or mode=='baseline'))
    return dict(zip(FIELDS, [mode,kind,c['id'],c['category'],c['question'],c['expected_status'],';'.join(expected),r['status'],r['answer'],';'.join(ids),';'.join(retrieved),terms,citation_ok,retrieval_ok,passed,r['latency_ms'],r['reason'],'pending']))

def load_previous(path, modes, cases, kind, model):
    info = json.loads((path/'live_metrics.json').read_text(encoding='utf-8'))
    if info['model'] != model or info['retriever'] != kind or set(info['modes']) != set(modes):
        raise ValueError('Resume requires the same model, retriever and evaluation modes. Use a fresh run if changing them.')
    expected = {(mode,c['id']):c for mode in modes for c in cases}
    rows = {}
    with (path/'live_results.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            key = (r['mode'],r['id']); c = expected.get(key)
            if key in rows or not c or r['retriever'] != kind or r['question'] != c['question'] or r['expected_status'] != c['expected_status'] or r['expected_ids'] != ';'.join(c['expected_ids']):
                raise ValueError('Existing results do not match current cases or retrieval configuration.')
            for b in BOOLS:
                if r[b] not in ('True','False'): raise ValueError('Invalid previous boolean result.')
                r[b] = r[b]=='True'
            r['latency_ms'] = int(r['latency_ms']); rows[key] = r
    return rows

def save(path,prefix,rows,modes,cases,kind,model):
    ordered = [rows[(m,c['id'])] for m in modes for c in cases if (m,c['id']) in rows]
    metrics = {}
    for m in modes:
        subset=[r for r in ordered if r['mode']==m]
        supported=[r for r in subset if r['expected_status']=='answered']; unsupported=[r for r in subset if r['expected_status']=='refused']
        metrics[m]={'total':len(cases),'attempted':len(subset),'pending':len(cases)-len(subset),'passed':sum(r['passed'] for r in subset),'answerable':sum(c['expected_status']=='answered' for c in cases),'answerable_passes':sum(r['passed'] for r in supported),'unsupported':sum(c['expected_status']=='refused' for c in cases),'correct_refusals':sum(r['actual_status']=='refused' for r in unsupported),'false_refusals':sum(r['actual_status']=='refused' for r in supported),'unsupported_answers':sum(r['actual_status']=='answered' for r in unsupported),'errors':sum(r['actual_status']=='error' for r in subset),'retrieval_hits':sum(r['retrieval_hit'] for r in supported),'mean_latency_ms':round(statistics.mean(r['latency_ms'] for r in subset),1) if subset else 0}
    csvpath=path/f'{prefix}_results.csv'; tmp=csvpath.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(ordered)
    tmp.replace(csvpath)
    metpath=path/f'{prefix}_metrics.json'; tmp=metpath.with_suffix('.tmp')
    tmp.write_text(json.dumps({'retriever':kind,'model':model,'scoring':'automated proxy; manual review pending; baseline ignores citation requirement; resumed runs preserve earlier cases and latency','modes':metrics},indent=2),encoding='utf-8');tmp.replace(metpath)
    return metrics

def run():
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--compare',action='store_true');p.add_argument('--retriever',choices=['semantic','lexical'],default='semantic');p.add_argument('--resume',action='store_true',help='Keep non-error results and rerun errors/unattempted cases.');p.add_argument('--request-interval',type=float,default=15,help='Minimum seconds between Gemini HTTP calls (including reviewer calls).');args=p.parse_args()
    if args.resume and not args.live: p.error('--resume requires --live')
    if args.request_interval<0: p.error('--request-interval must be nonnegative')
    load_dotenv(ROOT/'.env');os.environ['GEMINI_MIN_INTERVAL_SECONDS']=str(args.request_interval)
    path=ROOT/'evaluation';cases=json.loads((path/'test_cases.json').read_text());kind=args.retriever if args.live else 'lexical';provider=Gemini() if args.live else None;model=provider.model if provider else None
    modes=['baseline','basic','rag'] if args.live and args.compare else ['rag'] if args.live else ['offline'];prefix='live' if args.live else 'offline';rows={}
    if args.resume:
        try: rows=load_previous(path,modes,cases,kind,model)
        except (ValueError, OSError, KeyError) as exc: p.error(str(exc))
        print('Preserving',sum(r['actual_status']!='error' for r in rows.values()),'completed cases.',flush=True)
    if args.live:
        # Preserve first evaluation as immutable-by-convention evidence, including failed cases.
        for name in ('live_results.csv','live_metrics.json'):
            src=path/name;dest=path/('initial_'+name)
            if src.exists() and not dest.exists(): shutil.copy2(src,dest)
    retriever=Retriever(load_documents(),kind)
    for mode in modes:
        agent=Agent(retriever,provider,mode)
        for c in cases:
            key=(mode,c['id'])
            if key in rows and rows[key]['actual_status']!='error': continue
            row=score_case(c,agent.answer(c['question']),mode,kind); rows[key]=row
            metrics=save(path,prefix,rows,modes,cases,kind,model)
            print(mode,c['id'],'PASS' if row['passed'] else 'FAIL',row['actual_status'],row['reason'],flush=True)
            if args.live and row['actual_status']=='error' and 'HTTP 429' in row['reason']:
                print('Quota limit reached; checkpoint saved. Check AI Studio limits before resuming.',flush=True); print(json.dumps(metrics,indent=2));return
    print(json.dumps(save(path,prefix,rows,modes,cases,kind,model),indent=2))

if __name__=='__main__':run()

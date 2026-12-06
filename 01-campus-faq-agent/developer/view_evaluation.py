"""Generate a local-only HTML evidence viewer; no app route or API calls."""
import argparse
import csv
import html
import json
from pathlib import Path
import webbrowser
ROOT=Path(__file__).resolve().parents[1]
EVAL=ROOT/'evaluation'

def esc(value): return html.escape(str(value),quote=True)
def load_json(name):
    p=EVAL/name
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
def load_csv(name):
    p=EVAL/name
    if not p.exists(): return []
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def get_metrics(name):
    modes=load_json(name).get('modes',{})
    return modes.get('rag') or modes.get('offline') or {}
def percent(n,d): return 100*n/d if d else 0

def build():
    offline,initial,final=[get_metrics(n) for n in ('offline_metrics.json','initial_live_metrics.json','live_metrics.json')]
    rows=load_csv('live_results.csv'); rows=[r for r in rows if r.get('mode')=='rag']
    cases={r['id']:r for r in load_json('test_cases.json')}; review={r.get('id',r.get('test_id')):r for r in load_csv('source_review.csv')}
    def metric(title,v,caption): return f'<article class="metric"><p>{esc(title)}</p><strong>{esc(v)}</strong><p>{esc(caption)}</p></article>'
    def bar(label,n,d): return f'<div class="bar-row"><div class="bar-label"><span>{esc(label)}</span><strong>{n}/{d} ({percent(n,d):.2f}%)</strong></div><div class="bar-track"><div class="bar-fill" style="width:{min(100,percent(n,d)):.2f}%"></div></div></div>'
    def pair(m,n,d): return f'{m.get(n,0)}/{m.get(d,0)}' if m else 'Not available'
    n,d=final.get('passed',0),final.get('total',0)
    headline=''.join([metric('Automated pass rate',f'{percent(n,d):.2f}%' if final else 'Not available',pair(final,'passed','total')),metric('Expected-source retrieval hits',pair(final,'retrieval_hits','answerable'),'Answerable questions'),metric('Correct refusals',pair(final,'correct_refusals','unsupported'),'Unsupported questions'),metric('Execution errors',final.get('errors','Not available'),'Final live evaluation')])
    comp=''.join(bar(label,m.get('passed',0),m.get('total',0)) if m else f'<p>{esc(label)}: no saved results.</p>' for label,m in [('Offline diagnostic',offline),('Initial live RAG',initial),('Final live RAG',final)])
    groups={}
    for r in rows:
        group=groups.setdefault(r.get('category','other'),[0,0]);group[1]+=1;group[0]+=r.get('passed','').lower()=='true'
    breakdown=''.join(bar(k.replace('_',' ').capitalize(),*v) for k,v in groups.items()) or '<p>No live results.</p>'
    entries=[]
    for r in rows:
        case=cases.get(r['id'],{});passed=r.get('passed','').lower()=='true';state='passed' if passed else 'error' if r.get('actual_status')=='error' else 'failed';fields=[('Question',r['question']),('Expected outcome',r['expected_status']),('Expected terms','; '.join(case.get('required_terms',[])) or 'None'),('Expected source IDs',r['expected_ids'] or 'None'),('Actual outcome',r['actual_status']),('Actual answer',r['answer']),('Cited source IDs',r['cited_ids'] or 'None'),('Retrieved IDs',r['retrieved_ids'] or 'None'),('Keyword check',r['keyword_match']),('Citation check',r['citation_match']),('Retrieval hit',r['retrieval_hit']),('Reason',r['reason']),('Recorded latency (ms)',r['latency_ms']),('Human review',r.get('human_review','pending'))]
        sr=review.get(r['id']);
        if sr: fields.extend((k.replace('_',' ').capitalize(),v) for k,v in sr.items() if k not in ('id','test_id','question'))
        content=''.join(f'<p><strong>{esc(k)}:</strong> {esc(v)}</p>' for k,v in fields)
        entries.append(f'<details class="test" data-state="{state}"><summary><span>{esc(r["id"])} · {esc(r["question"])}</span><span class="{"pass" if passed else "fail"}">{state.capitalize()}</span></summary>{content}</details>')
    findings=''
    if initial.get('errors')==17 and final.get('errors')==0: findings+='<p>Initial evaluation recorded 17 HTTP 429 errors; the resumed report has zero execution errors after request pacing and checkpointing.</p>'
    if any(r.get('id')=='T16' and r.get('passed','').lower()=='false' for r in rows): findings+='<p>T16 is flagged as an automated scoring discrepancy. The recorded answer matches the expected year and local evidence. The original score is preserved; see the failure analysis and source review for details.</p>'
    styles=(ROOT/'frontend'/'style.css').read_text(encoding='utf-8')
    script="""const s=document.getElementById('filter'),q=document.getElementById('query');function filter(){let count=0;for(const r of document.querySelectorAll('.test')){r.hidden=!(s.value==='all'||r.dataset.state===s.value)||!r.textContent.toLowerCase().includes(q.value.toLowerCase());if(!r.hidden)count++}document.getElementById('count').textContent=count+' matching tests'}s.onchange=q.oninput=filter;filter();"""
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Campus FAQ | Developer evaluation</title><style>{styles}</style></head><body><main class="developer-main"><h1>Evaluation &amp; performance</h1><p>Local developer evidence viewer · generated from saved evaluation files</p><section><h2>Final live evaluation</h2><p class="fine">Automated checks are proxies, not independently verified factual accuracy. Mean recorded latency: {esc(final.get('mean_latency_ms','N/A'))} ms; includes throttling and retained earlier sessions.</p><div class="metric-grid">{headline}</div></section><section><h2>Performance comparison</h2>{comp}<div class="finding">{findings or '<p>See the saved reports and failure analysis.</p>'}</div></section><section><h2>Test category breakdown</h2>{breakdown}</section><section><h2>Individual test results</h2><p>Inspect actual responses, expected terms, citations and recorded outcomes. No data is sent to an external service.</p><div class="toolbar"><label>Search <input id="query" type="search" placeholder="Question or test ID"></label><label>Outcome <select id="filter"><option value="all">All</option><option value="passed">Passed</option><option value="failed">Failed</option><option value="error">Error</option></select></label></div><p id="count" class="fine" aria-live="polite"></p><div class="faq-list">{''.join(entries)}</div></section></main><script>{script}</script></body></html>'''

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--no-open',action='store_true');args=parser.parse_args()
    path=ROOT/'developer'/'evaluation-report.html';path.write_text(build(),encoding='utf-8');print(path)
    if not args.no_open: webbrowser.open(path.as_uri())
if __name__=='__main__':main()

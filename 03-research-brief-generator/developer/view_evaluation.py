"""Render the saved evaluation without provider calls (JSON or CSV records)."""
import csv, json, html, webbrowser
from backend.research import ROOT
from evaluation.evaluate import metrics
D=ROOT/'evaluation'

def rows_for(name):
    f=D/f'{name}_results.json'
    if f.exists(): return json.loads(f.read_text(encoding='utf-8-sig'))
    f=D/f'{name}_results.csv'
    if not f.exists(): return []
    def boolean(s):
        if s.lower() in ('true','false'): return s.lower()=='true'
        if s in ('','None','null'): return None
        raise ValueError('Unexpected evaluation verdict')
    with f.open(encoding='utf-8-sig',newline='') as handle:
        return [dict(r,expected=boolean(r['expected']),predicted=boolean(r['predicted']),claim=json.loads(r['claim'])) for r in csv.DictReader(handle)]

def build():
    modes={'baseline':'Contextual AI alone','deterministic':'Deterministic checks','hybrid':'Hybrid verification'}
    records={k:rows_for(k) for k in modes}; records={k:v for k,v in records.items() if v}
    e=lambda s:html.escape(str(s))
    out=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Research Intelligence — Evaluation</title><style>*{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;background:#f3f7fc;color:#0f172a;padding:32px;max-width:1440px;margin:auto}h1{font-size:32px;margin-bottom:4px}h2{font-size:22px}section,article{background:white;padding:24px;border:1px solid #e2e8f0;border-radius:16px;margin:16px 0}table{width:100%;border-collapse:collapse}td,th{padding:10px;text-align:left;border-bottom:1px solid #e2e8f0;vertical-align:top}small,p{color:#475569}input,select{font:inherit;padding:10px;border:1px solid #cbd5e1;border-radius:8px}input{width:100%;margin-bottom:10px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}.number{font-size:34px;font-weight:750;color:#2563eb}.track{height:9px;background:#e2e8f0;border-radius:8px;overflow:hidden}.bar{height:100%;background:#2563eb}.pass{color:#047857}.fail{color:#b91c1c}.scroll{overflow-x:auto}summary{cursor:pointer;font-weight:650}footer{color:#475569;font-size:14px}</style><h1>Research Intelligence — Evaluation</h1><p>Controlled regression study · 30 source-derived and deliberately altered claims</p><div class="cards">''']
    for k,rows in records.items():
        m=metrics(rows);out.append(f'<article><small>{modes[k]}</small><div class="number">{m["accuracy_all"]*100:.2f}%</div><strong>{m["correct"]}/{m["total"]} correct</strong><div class="track"><div class="bar" style="width:{m["accuracy_all"]*100:.2f}%"></div></div><p>{m["completed"]} completed · {m["errors"]} errors</p></article>')
    out.append('</div><section><h2>Verification comparison</h2><div class="scroll"><table><tr><th>Metric</th>'+''.join(f'<th>{modes[k]}</th>' for k in records)+'</tr>')
    for label,field in [('Error detection recall','error_detection_recall'),('False acceptance rate (completed invalid)','false_acceptance_rate_completed_invalid'),('False rejection rate (completed valid)','false_rejection_rate_completed_valid')]:
        out.append('<tr><th>'+label+'</th>'+''.join('<td>'+('—' if metrics(r)[field] is None else f'{metrics(r)[field]*100:.2f}%')+'</td>' for r in records.values())+'</tr>')
    out.append('</table></div><p>The contextual prompt assumes Python checks arithmetic. This is an ablation of the combined system, not a separately optimised AI-only benchmark. Scores describe this controlled set, not universal factual accuracy.</p></section><section><h2>Individual recorded outcomes</h2><input id="search" aria-label="Search evaluation cases" placeholder="Search IDs, categories, claims or reasons"><label>Outcome <select id="filter"><option value="all">All</option><option value="fail">Incorrect / incomplete</option><option value="pass">Correct</option></select></label>')
    for k,rows in records.items():
        out.append(f'<details {"open" if k=="hybrid" else ""}><summary>{modes[k]} — {len(rows)} cases</summary><div class="scroll"><table><thead><tr><th>ID / category</th><th>Expected</th><th>Predicted</th><th>Claim and reason</th></tr></thead><tbody>')
        for r in rows:
            c=r['claim'];ok=r['predicted'] is not None and r['predicted']==r['expected'];cl='pass' if ok else 'fail';label=lambda v:'Supported' if v is True else 'Reject' if v is False else 'Incomplete'; text=' | '.join(str(c.get(x,'')) for x in ['metric','value','unit','period','geography','kind','qualifier','text'] if c.get(x));out.append(f'<tr data-outcome="{cl}"><td>{e(r["id"])}<br><small>{e(r["category"])}</small></td><td>{label(r["expected"])}</td><td class="{cl}">{label(r["predicted"])}</td><td>{e(text)}<br><small>{e(r["reason"])}</small></td></tr>')
        out.append('</tbody></table></div></details>')
    out.append('''</section><footer>Reference outcomes are constructed from curated source evidence. Review original publications before relying on a brief.</footer><script>function filter(){const q=document.querySelector('#search').value.toLowerCase(),f=document.querySelector('#filter').value;document.querySelectorAll('tr[data-outcome]').forEach(r=>r.hidden=!(r.textContent.toLowerCase().includes(q)&&(f==='all'||r.dataset.outcome===f)))}document.querySelector('#search').oninput=filter;document.querySelector('#filter').onchange=filter;</script></html>''')
    return ''.join(out)

def run():
    path=D/'report.html';path.write_text(build(),encoding='utf-8');webbrowser.open(path.as_uri());print(path)
if __name__=='__main__':run()

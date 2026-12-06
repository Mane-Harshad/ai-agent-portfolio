"""Render the recorded evaluation separately from the public-facing product."""
import csv,json,html,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evaluation'
def load(n,default):
    p=E/n;return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default
def esc(v):return html.escape(str(v))
def rows_for(mode):
    rows=load(mode+'_results.json',None)
    if rows is not None:return rows
    path=E/(mode+'_results.csv')
    if not path.exists():return []
    with path.open(encoding='utf-8-sig',newline='') as f:
        return [{**r,'expected':json.loads(r['expected']),'actual':json.loads(r['actual']),'correct':r['correct'].lower()=='true','error':r['error'] or None} for r in csv.DictReader(f)]
def build():
    local=load('local_metrics.json',{});base=load('baseline_metrics.json',{});live=load('live_tool_run.json',{});rows=rows_for('local')+rows_for('baseline')
    def metric(t,v,s):return f'<article><small>{esc(t)}</small><strong>{esc(v)}</strong><p>{esc(s)}</p></article>'
    cards=metric('Local detection',f"{local.get('detection_correct',0)}/{local.get('detection_cases',0)}",'Deterministic tools')+metric('Local regression',f"{local.get('correct',0)}/{local.get('cases',0)}",'Detection and simulated failure cases')+metric('AI-only detection',f"{base['correct']}/{base['cases']}" if base else 'Pending','Live model baseline')+metric('Native tool calls',live.get('model_calls','Pending'),'Full workbook live run, separate from detection cases')
    table=''.join(f'<tr><td>{esc(r["id"])}</td><td>{esc(r["category"])}</td><td>{esc(r["mode"])}</td><td>{esc(json.dumps(r["expected"],ensure_ascii=False))}</td><td>{esc(json.dumps(r["actual"],ensure_ascii=False))}</td><td class="{"good" if r["correct"] else "bad"}">{"Correct" if r["correct"] else "Incorrect"}</td></tr>' for r in rows)
    traces=''.join(f'<tr><td>{esc(t["tool"])}</td><td>{esc(t["origin"])}</td><td>{esc(t["status"])}</td><td>{esc(t["duration_ms"])}</td></tr>' for t in live.get('trace',[]))
    def pct(v):return f'{v:.2%}' if isinstance(v,(int,float)) else 'Pending'
    comparison=[('Exact cases',f"{local.get('detection_correct',0)}/{local.get('detection_cases',0)}",f"{base.get('detection_correct',0)}/{base.get('detection_cases',0)}" if base else 'Pending'),('Exact case accuracy',pct(local.get('detection_correct',0)/max(1,local.get('detection_cases',0))),pct(base.get('accuracy')))]
    comparison += [(label,pct(local.get(k)),pct(base.get(k))) for label,k in [('Precision','precision'),('Recall','recall'),('F1','f1')]]
    comparison += [(label,local.get(k,'—'),base.get(k,'Pending')) for label,k in [('True positives','tp'),('False positives','fp'),('False negatives','fn'),('Errors','errors')]]
    page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Workflow Intelligence - Evaluation</title><style>*{{box-sizing:border-box}}body{{font:14px/1.6 system-ui,sans-serif;background:#f3f7fc;color:#0f172a;margin:0;padding:40px}}main{{max-width:1300px;margin:auto}}h1{{font-size:32px;letter-spacing:-.03em}}p,small{{color:#475569}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}}article,section{{background:white;border:1px solid #e2e8f0;border-radius:15px;padding:22px}}article strong{{display:block;font-size:32px;color:#2563eb}}section{{margin:20px 0;overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:left;font-size:13px}}td,th{{border-bottom:1px solid #e2e8f0;padding:12px;overflow-wrap:anywhere}}th{{background:#f8fafc}}.good{{color:#047857}}.bad{{color:#b91c1c}}input{{padding:11px;border:1px solid #cbd5e1;border-radius:8px;width:min(500px,100%);margin:12px 0}}@media(max-width:700px){{body{{padding:15px}}}}</style></head><body><main><h1>Workflow Intelligence — Evaluation</h1><p>Controlled regression study · Synthetic operational records</p><div class="grid">{cards}</div><section><h2>Detection comparison</h2><p>Compare the same 21 detection cases. The nine tool and recovery cases are simulated local regressions, not live API evaluations.</p><table><thead><tr><th>Metric</th><th>Local tools</th><th>AI-only baseline</th></tr></thead><tbody>{''.join(f'<tr><td>{esc(k)}</td><td>{esc(a)}</td><td>{esc(b)}</td></tr>' for k,a,b in comparison)}</tbody></table></section><section><h2>Live tool execution</h2><p>{esc(live.get('note_mode','Pending'))} note · {esc(live.get('status','Pending'))} · Controller checks are not model calls.</p><table><tr><th>Tool</th><th>Origin</th><th>Status</th><th>Duration (ms)</th></tr>{traces}</table></section><section><h2>Individual recorded outcomes</h2><input id="q" placeholder="Search cases, categories and outcomes" aria-label="Search cases"><table><thead><tr><th>Case</th><th>Category</th><th>Mode</th><th>Expected</th><th>Actual</th><th>Outcome</th></tr></thead><tbody id="rows">{table}</tbody></table></section><p>Controlled synthetic cases do not establish performance on arbitrary operational spreadsheets. Structural note checks cannot guarantee semantic correctness.</p></main><script>document.getElementById('q').addEventListener('input',e=>document.querySelectorAll('#rows tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(e.target.value.toLowerCase())))</script></body></html>'''
    return page
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--no-open',action='store_true');a=p.parse_args()
    path=E/'report.html';path.write_text(build(),encoding='utf-8');print(path)
    if not a.no_open:webbrowser.open(path.as_uri())
if __name__=='__main__':main()

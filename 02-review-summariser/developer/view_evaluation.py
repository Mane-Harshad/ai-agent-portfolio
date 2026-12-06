import csv,html,json,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evaluation'

def build():
    m=json.loads((E/'metrics.json').read_text(encoding='utf-8-sig'));esc=html.escape
    fields=[('Completed cases','completed',False),('Sentiment agreement (all cases)','sentiment_accuracy_all',True),('Sentiment macro F1 (completed)','sentiment_macro_f1_completed',True),('Theme micro F1 (completed)','theme_micro_f1_completed',True),('Exact theme match (completed)','exact_theme_match_completed',True)]
    cards=''.join('<tr><th>'+label+'</th>'+''.join('<td>'+ (f'{z[key]*100:.2f}%' if pct else f'{z[key]}/{z["total"]}')+'</td>' for z in (m['modes']['basic'],m['modes']['engineered']))+'</tr>' for label,key,pct in fields)
    repair=''
    old=E/'product_results_before_draft_repair.json';new=E/'product_results.json'
    if old.exists() and new.exists():
        from backend.analyser import validate_draft
        def count(p):
            rows=json.loads(p.read_text(encoding='utf-8-sig'))['reviews'];n=0
            for r in rows:
                try:validate_draft(r['draft']);n+=1
                except ValueError:pass
            return n,len(rows)
        a,b=count(old),count(new)
        repair=f'<section><h2>Draft safeguard audit</h2><div class="numbers"><div>Before repair<strong>{a[0]}/{a[1]}</strong></div><div>After repair<strong>{b[0]}/{b[1]}</strong></div></div><p>Updated guard applied to both saved exports. Passing does not establish semantic correctness or human approval.</p></section>'
    rows=list(csv.DictReader((E/'results.csv').open(encoding='utf-8-sig')));cols=['review_id','mode','review_text','expected_sentiment','actual_sentiment','expected_themes','actual_themes','status','error'];table='<table><thead><tr>'+''.join(f'<th>{esc(c.replace("_"," "))}</th>' for c in cols)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{esc(r.get(c,""))}</td>' for c in cols)+'</tr>' for r in rows)+'</tbody></table>'
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Review Intelligence | Evaluation</title><style>body{background:#f3f7fc;color:#0f172a;font:16px system-ui;margin:36px auto;max-width:1500px;padding:0 30px}section{background:white;border:1px solid #e2e8f0;padding:24px;border-radius:16px;margin:20px 0}h1{font-size:36px}h2{margin-top:0}table{border-collapse:collapse;background:white;width:100%;font-size:14px}td,th{padding:13px;border-bottom:1px solid #e2e8f0;text-align:left;vertical-align:top}thead th{background:#eff6ff}input{padding:12px;width:300px;border:1px solid #e2e8f0;border-radius:8px}.numbers{display:flex;gap:80px}.numbers strong{display:block;font-size:36px;color:#2563eb}p{color:#475569}.scroll{overflow:auto}</style><h1>Review Intelligence — Evaluation</h1><p>30 reviews · Separate AI-assisted references · Human verification pending</p><section><h2>Prompt comparison</h2><table><thead><tr><th>Metric</th><th>Basic</th><th>Engineered</th></tr></thead>'''+cards+'''</table><p>Structured prompting improves completion and sentiment agreement, but theme F1 is lower. Metrics use the recorded evaluation, not a new model run.</p></section>'''+repair+'''<section><h2>Individual results</h2><input id="q" aria-label="Search results" placeholder="Search results"><div class="scroll">'''+table+'''</div></section><script>document.querySelector('#q').oninput=e=>{for(const r of document.querySelectorAll('.scroll tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(e.target.value.toLowerCase())}</script></html>'''

def main():
    output=E/'report.html';output.write_text(build(),encoding='utf-8');webbrowser.open(output.as_uri());print(output)
if __name__=='__main__':main()

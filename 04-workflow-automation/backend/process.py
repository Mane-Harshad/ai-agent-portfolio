"""CLI processing and export, for a stopped local server."""
import argparse,json
from .main import execute
from . import store,export
from .core import Config

def main():
    p=argparse.ArgumentParser();p.add_argument('--confirm-public-material',action='store_true');p.add_argument('--local',action='store_true');p.add_argument('--export-state',action='store_true');p.add_argument('--reporting-date',default='2026-12-07');p.add_argument('--run-id');a=p.parse_args();store.init()
    if not a.export_state:
        if not a.local and not a.confirm_public_material:p.error('Inspect the input and confirm permitted non-confidential data first.')
        r=store.new_run(store.get('dataset'),Config(reporting_date=a.reporting_date));store.save_run(r);execute(r,not a.local)
    else:
        runs=store.get('runs');r=store.find_run(a.run_id) if a.run_id else next(iter(runs),None)
        if not r:p.error('No run available.')
    (store.ROOT/'evaluation/product_results.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Run:',r['id'],'Status:',r['status'],'Model tool calls:',r.get('model_calls',0),'Note:',r.get('note_mode'),'Metrics:',r.get('metrics'))
    for err in r.get('errors',[]):print('Notice:',err)
    if r.get('approved'):
        for ext,fn in [('pdf',export.pdf),('xlsx',export.xlsx),('md',export.markdown)]:
            v=fn(r);path=store.ROOT/f'docs/operations-report.{ext}';path.write_bytes(v.encode('utf-8') if isinstance(v,str) else v)
        print('Approved report files exported to docs/.')
    else:print('Review and approve the run in the website before exporting final reports.')
if __name__=='__main__':main()

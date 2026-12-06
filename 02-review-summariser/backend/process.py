"""Run the remaining product batches without interacting with the browser."""
import argparse,json
from pathlib import Path
from . import main as m
from fastapi import HTTPException

def run():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--drafts',action='store_true',help='Generate a pending response for all analyzed reviews');p.add_argument('--export-only',action='store_true',help='Export existing state without AI requests');a=p.parse_args()
    try:
        state=m.state();total=state['metrics']['total']
        if not total:raise SystemExit('Prepare or import reviews first.')
        if a.export_only:
            output=Path(__file__).resolve().parents[1]/'evaluation/product_results.json'
            output.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
            print('Exported existing product results without AI requests. Review before publishing.')
            return
        if not state['privacy_confirmed']:raise SystemExit('Review the CSV and confirm privacy in the website first.')
        while state['metrics']['analyzed']<total:
            state=m.analyse();print(f"Analyzed {state['metrics']['analyzed']}/{total}",flush=True)
        if not state['insights']:state=m.make_insights();print('Insights generated.',flush=True)
        if a.drafts:
            while any(r['analysis'] and not r['draft'] for r in state['reviews']):
                state=m.make_drafts(None);print(f"Drafted {sum(bool(r['draft']) for r in state['reviews'])}/{total}",flush=True)
        output=Path(__file__).resolve().parents[1]/'evaluation/product_results.json'
        output.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Saved analysis, insights and pending drafts to evaluation/product_results.json. Review before publishing.')
    except HTTPException as e:raise SystemExit(str(e.detail)+' Completed batches are saved; rerun to resume.')
if __name__=='__main__':run()

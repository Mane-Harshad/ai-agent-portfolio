"""Targeted follow-up on recorded response issues; never changes saved approvals or original results."""
import argparse,csv,json,os
from pathlib import Path
from backend import main as m
from backend.analyser import drafts,validate_draft
from backend.database import db,rows,getmeta
ROOT=Path(__file__).resolve().parents[1]
IDS=('R004','R026','R065','R073','R095')
def guard(text):
    try:validate_draft(text);return 'pass'
    except ValueError as e:return str(e)
def run():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--live',action='store_true',help='Generate five new candidate drafts without modifying the database');a=p.parse_args()
    source=ROOT/'evaluation/response_review.csv'
    with source.open(encoding='utf-8-sig',newline='') as f: originals={r['review_id']:r for r in csv.DictReader(f)}
    if not all(i in originals for i in IDS):raise SystemExit('Original response review is missing targeted IDs.')
    result=[]
    if a.live:
        with db() as c:
            if not getmeta(c,'privacy_confirmed',False):raise SystemExit('Confirm privacy for the active collection first.')
            active={r['id']:r for r in rows(c)}
        if any(i not in active or active[i]['review_text']!=originals[i]['review_text'] for i in IDS):raise SystemExit('Active collection does not match the recorded evaluation.')
        provider=m.get_provider()
    for i in IDS:
        old=originals[i];r={'review_id':i,'review_text':old['review_text'],'original_draft':old['draft'],'updated_guard_on_original':guard(old['draft']),'candidate_draft':'','candidate_guard':'not run','human_review':'pending'}
        if a.live:
            try:
                r['candidate_draft']=drafts(provider,[active[i]])[i];r['candidate_guard']='pass'
            except Exception as e:
                r['candidate_guard']=str(e) if isinstance(e,(ValueError,m.ProviderError)) else 'Unexpected generation failure.'
        result.append(r);print(i,r['updated_guard_on_original'],r['candidate_guard'],flush=True)
    target=ROOT/'evaluation'/('draft_followup_live.csv' if a.live else 'draft_followup_guard.csv')
    with target.open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    print('Saved',target.name,'; original results and response statuses unchanged. Human review required.')
if __name__=='__main__':run()

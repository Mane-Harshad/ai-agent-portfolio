"""Inspect existing drafts; optionally regenerate flagged records without approving them."""
import argparse,csv,json,shutil
from pathlib import Path
from . import main as m
from .database import db,rows,getmeta,history
from .analyser import validate_draft,drafts
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evaluation'

def guard(text):
    try:validate_draft(text);return 'pass'
    except ValueError as e:return str(e)

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repair',action='store_true',help='Revoke invalid approvals and regenerate flagged drafts; no automatic approval')
    args=p.parse_args()
    with m.lock,db() as c:
        m.load_sample(c);active=rows(c);fp=getmeta(c,'fingerprint');privacy=getmeta(c,'privacy_confirmed',False)
        flagged=[r for r in active if r['draft'] and guard(r['draft'])!='pass']
    if not active:raise SystemExit('No active reviews.')
    print(f'{len(flagged)} flagged drafts, {sum(r["status"]=="approved" for r in flagged)} previously approved.',flush=True)
    for r in flagged:print(r['id'],r['status'],guard(r['draft']))
    if not args.repair:return
    if not privacy:raise SystemExit('Confirm privacy in the application first.')
    E.mkdir(exist_ok=True)
    old=E/'product_results.json';backup=E/'product_results_before_draft_repair.json'
    if old.exists() and not backup.exists():
        if json.loads(old.read_text(encoding='utf-8-sig')).get('fingerprint')!=fp:raise SystemExit('Product export belongs to a different collection; preserve it separately before repair.')
        shutil.copy2(old,backup)
    # Save old drafts as evidence before changing any records; preserve across resumed runs.
    log=E/'legacy_draft_audit.csv';existing={}
    if log.exists():
        with log.open(encoding='utf-8-sig',newline='') as f:existing={r['review_id']:r for r in csv.DictReader(f)}
        if any(r['fingerprint']!=fp for r in existing.values()):raise SystemExit('Previous audit belongs to a different collection.')
    fields=['fingerprint','review_id','original_status','original_draft','original_guard','repair_status','replacement_draft']
    def save_log():
        tmp=log.with_suffix('.tmp')
        with tmp.open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(existing.values())
        tmp.replace(log)
    for r in flagged:
        existing.setdefault(r['id'],dict(zip(fields,[fp,r['id'],r['status'],r['draft'],guard(r['draft']),'pending',''])))
    save_log()
    with m.lock,db() as c:m.revalidate_approvals(c)
    # Reuse recorded live candidates only if both the review and previous draft match exactly.
    candidates={};source=E/'draft_followup_live.csv'
    if source.exists():
        with source.open(encoding='utf-8-sig',newline='') as f:candidates={r['review_id']:r for r in csv.DictReader(f)}
    def store(original,new):
        new=validate_draft(new)
        with m.lock,db() as c:
            current=next((r for r in rows(c) if r['id']==original['id']),None)
            if getmeta(c,'fingerprint')!=fp or current is None or current['draft']!=original['draft']:raise SystemExit('Active draft changed during repair; stop other writers and rerun.')
            rev=current['revision']+1
            c.execute("UPDATE reviews SET draft=?,status='pending',revision=? WHERE id=?",(new,rev,original['id']))
            history(c,original['id'],'generated',rev)
        existing[original['id']].update(repair_status='replacement pending human approval',replacement_draft=new);save_log()
    remaining=[]
    for r in flagged:
        cand=candidates.get(r['id'],{})
        if cand.get('review_text')==r['review_text'] and cand.get('original_draft')==r['draft'] and cand.get('candidate_guard')=='pass' and guard(cand.get('candidate_draft'))=='pass':store(r,cand['candidate_draft']);print(r['id'],'reused validated follow-up candidate',flush=True)
        else:remaining.append(r)
    failure=None
    while remaining:
        try:
            output,batch=m.adaptive(drafts,remaining[:m.batch_size()])
            for r in batch:store(r,output[r['id']]);print(r['id'],'replacement pending approval',flush=True)
            remaining=remaining[len(batch):]
        except (ValueError,m.ProviderError) as e:
            failure=str(e);break
    state=m.state();old.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    count=sum(bool(r['draft']) and guard(r['draft'])!='pass' for r in state['reviews'])
    print(f'Exported current state; {count} drafts still flagged. No draft automatically approved.')
    if failure:raise SystemExit(f'Repair stopped: {failure}. Completed changes saved; rerun --repair to resume.')
if __name__=='__main__':run()

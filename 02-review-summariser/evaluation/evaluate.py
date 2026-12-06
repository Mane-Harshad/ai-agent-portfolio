"""Evaluate the fixed 30-review subset. References are AI-assisted unless manually reviewed."""
import argparse,csv,json,os,random,time
from pathlib import Path
from collections import Counter
from dotenv import load_dotenv
from backend.database import db,rows,load_sample,getmeta
from backend.analyser import classify,references,validate_draft
from backend.llm import Gemini,ProviderError
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evaluation'
def save(path,obj):
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf-8');temp.replace(path)
def ratio(a,b):return round(a/b,4) if b else None
def f1(p,r):return round(2*p*r/(p+r),4) if p is not None and r is not None and p+r else 0

def metrics(records):
    n=len(records);completed=[r for r in records if r.get('prediction')];tp=fp=fn=sent=0;cm=Counter();exact=0;quotes=0
    for r in completed:
        ref=r['reference']; pred=r['prediction']; a=set(ref['themes']);b={x['theme'] for x in pred['aspects']};tp+=len(a&b);fp+=len(b-a);fn+=len(a-b);sent+=ref['sentiment']==pred['sentiment'];cm[(ref['sentiment'],pred['sentiment'])]+=1;exact+=a==b;quotes+=len(pred['aspects'])
    p=ratio(tp,tp+fp);rec=ratio(tp,tp+fn);labels=['positive','mixed','neutral','negative'];per=[]
    for label in labels:
        t=cm[label,label];fpos=sum(v for (a,b),v in cm.items() if b==label and a!=label);fneg=sum(v for (a,b),v in cm.items() if a==label and b!=label)
        if t+fpos+fneg:per.append(f1(ratio(t,t+fpos),ratio(t,t+fneg)))
    return {'total':n,'completed':len(completed),'pending_or_errors':n-len(completed),'sentiment_accuracy_completed':ratio(sent,len(completed)),'sentiment_accuracy_all':ratio(sent,n),'sentiment_macro_f1_completed':round(sum(per)/len(per),4) if per else None,'theme_precision_completed':p,'theme_recall_completed':rec,'theme_micro_f1_completed':f1(p,rec),'exact_theme_match_completed':ratio(exact,len(completed)),'valid_evidence_excerpts':quotes,'confusion':{a:{b:cm[a,b] for b in labels} for a in labels}}
def report(checkpoint,rs):
    allrecords=[];out={};byid={r['id']:r for r in rs}
    for mode in ('basic','engineered'):
        group=[]
        for rid in checkpoint['ids']:
            ref=checkpoint['references'].get(rid)
            if not ref:continue
            pred=checkpoint[mode].get(rid);r={'id':rid,'reference':ref,'prediction':pred,'mode':mode,'error':checkpoint['errors'].get(mode+':'+rid,'')};group.append(r);allrecords.append(r)
        out[mode]=metrics(group);out[mode]['selected_total']=len(checkpoint['ids']);out[mode]['missing_reference']=len(checkpoint['ids'])-len(group)
    with (OUT/'results.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['review_id','mode','review_text','expected_sentiment','actual_sentiment','expected_themes','actual_themes','sentiment_pass','theme_exact_match','evidence','status','error','reference_provenance']);w.writeheader()
        for r in allrecords:
            pred=r['prediction'];ref=r['reference'];a=set(ref['themes']);b={x['theme'] for x in pred['aspects']} if pred else set();w.writerow({'review_id':r['id'],'mode':r['mode'],'review_text':byid[r['id']]['review_text'],'expected_sentiment':ref['sentiment'],'actual_sentiment':pred['sentiment'] if pred else '', 'expected_themes':' | '.join(sorted(a)),'actual_themes':' | '.join(sorted(b)),'sentiment_pass':ref['sentiment']==pred['sentiment'] if pred else '', 'theme_exact_match':a==b if pred else '', 'evidence':json.dumps(pred['aspects'],ensure_ascii=False) if pred else '', 'status':'completed' if pred else 'error' if r['error'] else 'pending','error':r['error'],'reference_provenance':ref.get('annotation','unspecified')})
    drafts=[r for r in rs if r['draft']];sample=[byid[i] for i in checkpoint['ids']];sampledrafts=[r for r in sample if r['draft']];guardpass=0
    with (OUT/'response_review.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['review_id','review_text','draft','automatic_guard_pass','relevance','politeness','unsupported_promises','human_review']);w.writeheader()
        for r in sampledrafts:
            try:validate_draft(r['draft']);passed=True;guardpass+=1
            except ValueError:passed=False
            w.writerow({'review_id':r['id'],'review_text':r['review_text'],'draft':r['draft'],'automatic_guard_pass':passed,'relevance':'pending','politeness':'pending','unsupported_promises':'pending','human_review':'pending'})
    save(OUT/'metrics.json',{'dataset_fingerprint':checkpoint['fingerprint'],'model':checkpoint['model'],'reference_provenance':'Separate AI-assisted annotation; not independent human ground truth. See individual reference records.','selected_reviews':len(checkpoint['ids']),'references_completed':len(checkpoint['references']),'modes':out,'product':{'reviews':len(rs),'analyzed':sum(bool(r['analysis']) for r in rs),'drafted':len(drafts),'approved':sum(r['status']=='approved' for r in rs),'sample_drafts':len(sampledrafts),'sample_draft_guard_passes':guardpass,'manual_quality_review':'pending'}})
    save(OUT/'test_cases.json',[{'review_id':i,'review_text':byid[i]['review_text'],'rating':byid[i]['rating'],'reference':checkpoint['references'].get(i)} for i in checkpoint['ids']])
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--request-interval',type=float,default=5);p.add_argument('--reset',action='store_true');args=p.parse_args();load_dotenv(ROOT/'.env');os.environ['GEMINI_MIN_INTERVAL_SECONDS']=str(max(0,args.request_interval));provider=Gemini()
    with db() as c:
        load_sample(c);rs=rows(c);fingerprint=getmeta(c,'fingerprint')
        if not getmeta(c,'privacy_confirmed'):raise SystemExit('Review and confirm collection privacy in the website before evaluation.')
    if len(rs)<30:raise SystemExit('At least 30 real reviews required.')
    file=OUT/'checkpoint.json';byid={r['id']:r for r in rs}
    if file.exists() and not args.reset:
        checkpoint=json.loads(file.read_text(encoding='utf-8'))
        if checkpoint['fingerprint']!=fingerprint or checkpoint['model']!=provider.model:raise SystemExit('Different collection or model; preserve old artifacts before --reset.')
    else:
        ids=sorted(random.Random(73).sample(list(byid),30));checkpoint={'fingerprint':fingerprint,'model':provider.model,'ids':ids,'references':{},'basic':{},'engineered':{},'errors':{}}
    for mode in ('references','basic','engineered'):
        remaining=[i for i in checkpoint['ids'] if i not in checkpoint[mode]]
        # Small reference batches; invalid response is split once to isolate cases.
        def execute(ids):
            try:
                batch=[byid[i] for i in ids];result=references(provider,batch) if mode=='references' else classify(provider,batch,basic=mode=='basic');checkpoint[mode].update(result)
                for i in ids:checkpoint['errors'].pop(mode+':'+i,None)
            except ProviderError as e:
                for i in ids:checkpoint['errors'][mode+':'+i]=str(e)
                save(file,checkpoint);report(checkpoint,rs);raise SystemExit('Provider error; rerun the command to resume. '+str(e))
            except ValueError as e:
                if len(ids)>1:
                    mid=len(ids)//2;execute(ids[:mid]);execute(ids[mid:]);return
                checkpoint['errors'][mode+':'+ids[0]]=str(e)
            save(file,checkpoint);report(checkpoint,rs);print(f'{mode}: {len(checkpoint[mode])}/30 completed',flush=True)
        for i in range(0,len(remaining),5):execute(remaining[i:i+5])
    print('Evaluation saved. Review the AI-assisted reference labels and response_review.csv before publishing. Re-run to retry unresolved cases.')
if __name__=='__main__':main()

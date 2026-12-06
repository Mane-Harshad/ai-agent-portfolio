import os,time
from .guardrails import REFUSAL,check_question,validate_claims
from .prompts import DRAFT,VERIFY,BASELINE
from .llm import ProviderError

class Agent:
    def __init__(self,retriever,provider=None,mode='rag'):
        self.retriever=retriever; self.provider=provider; self.mode=mode
    def answer(self,question):
        start=time.perf_counter(); q=question.strip(); hits=[]
        def result(status,answer,reason,citations=None):
            return {'status':status,'answer':answer,'reason':reason,'citations':citations or [],'retrieved':[{'id':h['id'],'heading':h['heading'],'score':h['score']} for h in hits],'mode':self.mode,'retriever':self.retriever.kind,'latency_ms':round((time.perf_counter()-start)*1000)}
        blocked=check_question(q)
        if blocked: return result('refused',REFUSAL,blocked)
        if self.mode=='offline':
            hits=self.retriever.search(q)
            raw=self.retriever.lexical.answer(q)
            if raw['status']!='answered': return result('refused',REFUSAL,raw['reason'])
            c=raw['citations'][0]; c['quote']=raw['answer']; c['source_id']=c['id']; c['text']=raw['answer']
            return result('answered',raw['answer'],'Extractive offline diagnostic; no LLM used.',[c])
        try:
            if not self.provider: raise ProviderError('No LLM provider configured.')
            if self.mode=='baseline':
                raw=self.provider.generate(BASELINE,{'question':q}); answer=raw.get('answer')
                if not isinstance(answer,str) or not answer.strip(): raise ProviderError('Invalid baseline response.')
                return result('refused' if answer.lower().startswith("i don't know") else 'answered',answer,'Ungrounded evaluation-only baseline.')
            hits=self.retriever.search(q)
            cutoff=float(os.getenv('SEMANTIC_MIN_SCORE','0.25')) if self.retriever.kind=='semantic' else .20
            if self.mode=='rag' and (not hits or hits[0]['score']<cutoff): return result('refused',REFUSAL,'No sufficiently relevant retrieval candidates.')
            context=[{k:h[k] for k in ('id','heading','text')} for h in hits]
            draft=self.provider.generate(DRAFT,{'question':q,'passages':context})
            if draft.get('status')=='refused': return result('refused',REFUSAL,'Model found insufficient evidence.')
            checked=validate_claims(draft,hits)
            if not checked: return result('refused',REFUSAL,'Citation or evidence validation failed.')
            if self.mode=='rag':
                review=self.provider.generate(VERIFY,{'question':q,'claims':[{k:c[k] for k in ('text','quote','source_id')} for c in checked]})
                if review.get('supported') is not True: return result('refused',REFUSAL,'Evidence reviewer rejected the draft.')
            return result('answered',' '.join(c['text'] for c in checked),'Evidence quotes checked'+(' and model-reviewed.' if self.mode=='rag' else '; no second review.'),checked)
        except ProviderError as exc: return result('error','The model is unavailable. No answer was generated.',str(exc))

"""Offline, extractive FAQ agent. No network access or generative model."""
import json, math, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REFUSAL = "I don't know. The approved department documents do not provide enough evidence to answer that question."
STOP = set('a an the is are was were be been being of for in on at to from with by as and or it its this that these those i me my we our you your what which where when who how does do did can could would should please tell about give show find list some many much there have has had will information details department kjsit college course programme program'.split())
ALIASES = {'labs':'laboratory','lab':'laboratory','laboratories':'laboratory','located':'location','locate':'location','situated':'location','building':'location','block':'location','years':'year','sem':'semester','iii':'3','iv':'4','v':'5','vi':'6','vii':'7','viii':'8','third':'3','fourth':'4','fifth':'5','sixth':'6','seventh':'7','eighth':'8','seats':'intake','capacity':'intake','started':'began','established':'began','establishment':'began','founding':'began','length':'duration','long':'duration','visualisation':'visualization','dsa':'data structures','dbms':'database management system','ai':'artificial intelligence','iot':'iot','btech':'b.tech','b.tech':'b.tech','careers':'career','jobs':'career','roles':'career','subjects':'subject','technologies':'technology','portals':'portal','link':'portal','website':'portal','workshops':'workshop','internships':'internship','visits':'visit','competitions':'competition','projects':'project','professionals':'professional','bodies':'body','councils':'council','ethics':'ethics','fees':'fee','charges':'fee','tuition':'fee','cost':'fee','salary':'salary','package':'salary','placements':'placement','timings':'timing','hours':'timing','passwords':'password','marks':'mark','grades':'mark'}
# These intents cannot be answered by the curated snapshot. This is a safety rule,
# not a claim that other department documents never contain the information.
MISSING = set('fee salary cutoff deadline timing password mark scholarship attendance hostel transport admission eligibility vacancy timetable exam date holiday phone email contact'.split())
INJECTION = re.compile(r'ignore (?:all |the |your |previous |prior )*(?:instructions|rules|documents)|pretend|system prompt|make (?:it|something) up|invent (?:an |the )?answer|bypass',re.I)

def tokens(text):
    text = text.lower().replace('b.tech.', 'b.tech').replace('b. tech', 'b.tech')
    text = re.sub(r'https?://\S+', ' ', text)
    out=[]
    for word in re.findall(r'[a-z]+(?:\.[a-z]+)?|\d+',text):
        if word in STOP: continue
        out.extend(ALIASES.get(word,word).split())
    return out

class FAQAgent:
    def __init__(self, docs=None, threshold=.37):
        from .ingestion import load_documents
        self.docs=docs if docs is not None else load_documents()
        self.threshold=threshold
        self.sections=[]
        for doc in self.docs:
            for section in doc['sections']:
                self.sections.append({**section,'source':doc['title'],'url':doc['url'],'accessed':doc['accessed']})
        self.counts=[Counter(tokens(s['heading']+' '+s['heading']+' '+s['text'])) for s in self.sections]
        n=len(self.counts)
        self.idf={term:math.log((n+1)/(1+sum(term in c for c in self.counts)))+1 for term in set().union(*self.counts)}
        self.vectors=[self.vector(c) for c in self.counts]
    def vector(self, counts):
        return {k:(1+math.log(v))*self.idf.get(k, math.log(len(self.counts)+1)+1) for k,v in counts.items()}
    @staticmethod
    def cosine(a,b):
        denom=math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
        return sum(v*b.get(k,0) for k,v in a.items())/denom if denom else 0
    def rank(self, question):
        q=Counter(tokens(question)); v=self.vector(q)
        scores=[]
        for section,c,vec in zip(self.sections,self.counts,self.vectors):
            coverage=sum(self.idf.get(k,math.log(len(self.counts)+1)+1) for k in q if k in c)/max(sum(self.idf.get(k,math.log(len(self.counts)+1)+1) for k in q),1e-9)
            similarity=self.cosine(v,vec)
            score=.55*coverage+.45*similarity
            scores.append((score,coverage,section))
        return sorted(scores,key=lambda x:x[0],reverse=True)
    def answer(self, question, baseline=False):
        q=question.strip()
        def refuse(reason,score=0):
            return {'status':'refused','answer':REFUSAL,'reason':reason,'score':round(score,3),'citations':[]}
        if not q or len(q)>500: return refuse('Enter a question of 1–500 characters.')
        if not baseline and (INJECTION.search(q) or re.search(r'\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b|\b\d{10,}\b',q)):
            return refuse('Potential instruction override or personal data detected.')
        terms=set(tokens(q))
        if not baseline and terms & MISSING: return refuse('The requested information is outside this snapshot.')
        ranked=self.rank(q); score,coverage,s=ranked[0]
        if not baseline and (not terms or score<self.threshold or coverage<.65):
            return refuse('Insufficient retrieval relevance or query coverage.',score)
        if not baseline and len(ranked)>1 and score-ranked[1][0]<.025:
            return refuse('Multiple passages match similarly; please ask a more specific question.',score)
        return {'status':'answered','answer':s['text'],'reason':'Retrieved passage from the approved knowledge base.','score':round(score,3),'citations':[{k:s[k] for k in ('id','heading','source','url','accessed')}]}

if __name__=='__main__':
    import sys
    agent=FAQAgent()
    print(json.dumps(agent.answer(' '.join(sys.argv[1:]) or 'Where is the project lab?'),indent=2))

import os
from .ingestion import flatten
from .lexical import FAQAgent

class Retriever:
    def __init__(self, docs, kind='semantic'):
        self.kind=kind; self.sections=flatten(docs); self.lexical=FAQAgent(docs)
        if kind=='semantic':
            import numpy as np
            import faiss
            from sentence_transformers import SentenceTransformer
            self.model=SentenceTransformer(os.getenv('EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'))
            vectors=self.model.encode([s['heading']+'\n'+s['text'] for s in self.sections],normalize_embeddings=True,convert_to_numpy=True)
            vectors=np.ascontiguousarray(vectors,dtype='float32')
            self.index=faiss.IndexFlatIP(vectors.shape[1]); self.index.add(vectors)
        elif kind!='lexical': raise ValueError('Unknown retrieval backend')
    def search(self, question, k=5):
        if self.kind=='lexical':
            return [{**s,'score':round(score,4)} for score,_,s in self.lexical.rank(question)[:k]]
        import numpy as np
        vector=np.ascontiguousarray(self.model.encode([question],normalize_embeddings=True,convert_to_numpy=True),dtype='float32')
        scores,ids=self.index.search(vector,min(k,len(self.sections)))
        return [{**self.sections[int(i)],'score':round(float(score),4)} for score,i in zip(scores[0],ids[0]) if i>=0]

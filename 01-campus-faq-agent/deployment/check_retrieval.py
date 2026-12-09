"""Actual ONNX smoke test at cloud build time; no Gemini requests."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.ingestion import load_documents
from backend.public_retrieval import PublicRetriever

r=PublicRetriever(load_documents())
assert r.vectors.shape==(24,384),r.vectors.shape
cases=json.loads((ROOT/'evaluation'/'test_cases.json').read_text(encoding='utf-8'))
answerable=[c for c in cases if c['expected_status']=='answered']
hits=0; complete=0
for c in answerable:
    found=r.search(c['question']); ids={h['id'] for h in found}
    match=bool(ids.intersection(c['expected_ids']))
    hits+=match
    complete+=set(c['expected_ids']).issubset(ids)
    print(c['id'], 'hit' if match else 'miss', ', '.join(h['id'] for h in found))
print(f'Public ONNX retrieval: {hits}/{len(answerable)} answerable cases with at least one expected passage in top five. Not an answer accuracy score.')
print(f'All expected passages present: {complete}/{len(answerable)}. Multi-part queries may need additional review.')
assert hits==len(answerable), 'Public retrieval misses a previously covered case; investigate before publishing.'

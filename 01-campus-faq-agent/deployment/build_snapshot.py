"""Regenerate static public source snapshot after changing reviewed documents."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.ingestion import load_documents
(ROOT/'deployment'/'sources.json').write_text(json.dumps(load_documents(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

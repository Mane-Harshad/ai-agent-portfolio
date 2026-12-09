"""Fetch the official pinned ONNX model at backend build time, not startup."""
import hashlib
from pathlib import Path
import requests

REV = '855bcf54d21334332f75db10bdd48970ff0ef547'
BASE = f'https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REV}/'
DEST = Path(__file__).resolve().parent / 'model'
FILES = {'tokenizer.json': ('tokenizer.json', 2_000_000),
         'onnx/model_quint8_avx2.onnx': ('model.onnx', 35_000_000)}

if __name__ == '__main__':
    DEST.mkdir(exist_ok=True)
    for remote,(name,limit) in FILES.items():
        target = DEST / name
        tmp = target.with_suffix('.part')
        try:
            digest = hashlib.sha256(); size = 0
            with requests.get(BASE+remote, stream=True, timeout=(15,120)) as response:
                response.raise_for_status()
                with tmp.open('wb') as output:
                    for chunk in response.iter_content(65536):
                        size += len(chunk)
                        if size > limit: raise RuntimeError('Unexpected model artifact size')
                        digest.update(chunk); output.write(chunk)
            if size < 1000: raise RuntimeError('Incomplete model artifact')
            tmp.replace(target)
            print(f'{name}: {size} bytes; SHA256 {digest.hexdigest()}')
        finally:
            tmp.unlink(missing_ok=True)

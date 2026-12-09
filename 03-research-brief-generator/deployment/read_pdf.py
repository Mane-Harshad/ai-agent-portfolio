"""Bounded text extraction in a disposable child process; no OCR."""
import sys
import fitz
try:
    import resource
    baseline=next(int(line.split()[1])*1024 for line in open("/proc/self/status") if line.startswith("VmSize:")) if sys.platform.startswith("linux") else 384*1024*1024
    limit=baseline+64*1024*1024
    resource.setrlimit(resource.RLIMIT_AS,(limit,limit))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
except ImportError:pass
with fitz.open(stream=sys.stdin.buffer.read(1_000_001),filetype='pdf') as doc:
    if doc.needs_pass or len(doc)>20:raise ValueError('Encrypted or too many pages')
    pieces=[];n=0
    for page in doc:
        t=page.get_text();n+=len(t)
        if n>12000:raise ValueError('Text exceeds limit')
        pieces.append(t)
    sys.stdout.buffer.write('\n'.join(pieces).encode('utf-8'))

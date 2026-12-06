import csv, io, math, re, hashlib
from pathlib import Path

PATTERNS = [r'(?i)\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b', r'(?<!\w)(?:\+?\d[\d ()\-.]{7,}\d)(?!\w)', r'(?i)\b(?:booking|reservation|passport|student|customer)\s*(?:id|number|no\.?|reference|#)\s*[:#]?\s*[A-Z0-9-]+', r'https?://\S+', r'(?i)\b(?:mr|mrs|ms|dr)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b']

def sanitize(text):
    text = str(text or '').strip()
    for pat in PATTERNS: text = re.sub(pat, '[redacted]', text)
    # Common self-identifying phrases and named staff mentions; not exhaustive NER.
    text = re.sub(r'\b(?:[Mm]y name is|[Ss]igned by|[Ss]pecial thanks to|[Tt]hanks to|[Ss]hout out to)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?', '[redacted]', text)
    return ' '.join(text.split())

def normalize_row(row, i):
    txt = sanitize(row.get('review_text', ''))
    if not txt or len(txt)>4000: raise ValueError(f'Row {i}: review_text must be 1–4000 characters.')
    try: rating=float(row['rating']); scale=float(row.get('rating_scale') or 10)
    except (ValueError, KeyError, TypeError): raise ValueError(f'Row {i}: numeric rating is required.') from None
    if not math.isfinite(rating) or not math.isfinite(scale) or scale not in (5,10) or not 0<=rating<=scale: raise ValueError(f'Row {i}: rating must be between 0 and rating_scale (5 or 10).')
    return {'id':f'R{i:03d}','review_text':txt,'rating':rating,'rating_scale':scale,'property':sanitize(row.get('property') or 'Imported property')[:120], 'source_row':str(row.get('source_row') or i)[:80], 'review_date':str(row.get('review_date') or '')[:30]}

def parse_csv(raw):
    if len(raw)>2_000_000: raise ValueError('CSV is too large (2 MB maximum).')
    try: reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    except UnicodeError: raise ValueError('Use a UTF-8 CSV.') from None
    if not reader.fieldnames or not {'review_text','rating'}<=set(reader.fieldnames): raise ValueError('Required columns: review_text, rating. Optional: rating_scale, property.')
    rows=[]; seen=set()
    for row in reader:
        if len(rows)>=1000: raise ValueError('Maximum 1,000 unique reviews per collection.')
        r=normalize_row(row,len(rows)+1); key=r['review_text'].casefold()
        if key not in seen: seen.add(key); rows.append(r)
    if not rows: raise ValueError('No usable reviews.')
    if len({r['rating_scale'] for r in rows})!=1: raise ValueError('Use a single rating scale for the collection.')
    if len({r['property'] for r in rows})!=1: raise ValueError('Import reviews for one property at a time.')
    return rows

def fingerprint(rows): return hashlib.sha256('\n'.join(f"{r['id']}|{r['rating']}|{r['review_text']}" for r in rows).encode()).hexdigest()

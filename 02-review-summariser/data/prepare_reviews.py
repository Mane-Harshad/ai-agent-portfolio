"""Prepare a reproducible, anonymized 100-review single-property sample."""
import argparse,csv,hashlib,json,random,zipfile,io,tempfile,shutil
from pathlib import Path
from collections import Counter
import requests
from backend.preprocessing import sanitize,normalize_row
ROOT=Path(__file__).resolve().parents[1]
SOURCE='https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe'
URL='https://www.kaggle.com/api/v1/datasets/download/jiashenliu/515k-hotel-reviews-data-in-europe'
MIRROR='https://huggingface.co/datasets/Dricz/515k-Hotel-Reviews-In-Europe/resolve/cdaea79962c5d667dd5177956ef0353001f6ade3/Hotel_Reviews.csv'
HOTEL='Britannia International Hotel Canary Wharf'

def download(dest):
    errors=[]
    for url in (URL,MIRROR):
        try:
            with requests.get(url,stream=True,timeout=(15,120)) as resp:
                resp.raise_for_status()
                with dest.open('wb') as f:
                    for chunk in resp.iter_content(1024*1024):
                        f.write(chunk)
                        if f.tell()>500_000_000: raise ValueError('Download exceeds size limit.')
            if zipfile.is_zipfile(dest): return url
            with dest.open('rb') as f:
                if b'Hotel_Name' in f.read(4096): return url
            raise ValueError('Downloaded file is not the expected CSV or ZIP.')
        except (requests.RequestException,ValueError) as e: errors.append(type(e).__name__)
    raise SystemExit('Automatic download failed. Download Hotel_Reviews.csv or its ZIP from '+SOURCE+' and run with --csv PATH.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',type=Path);p.add_argument('--hotel',default=HOTEL);p.add_argument('--seed',type=int,default=42);p.add_argument('--overwrite',action='store_true');args=p.parse_args()
    out=ROOT/'data/reviews.csv'; meta=ROOT/'data/sources.json'
    if out.exists() and not args.overwrite: raise SystemExit('Sample already exists. Use --overwrite only if intentionally replacing it.')
    with tempfile.TemporaryDirectory() as temp:
        file=args.csv or Path(temp)/'download'; retrieved='user-supplied original dataset'
        if not args.csv: print('Downloading original public dataset...');retrieved=download(file)
        h=hashlib.sha256()
        with file.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
        archive=zipfile.ZipFile(file) if zipfile.is_zipfile(file) else None
        if archive:
            names=[n for n in archive.namelist() if n.lower().endswith('.csv')]
            if not names: raise SystemExit('ZIP contains no CSV.')
            stream=io.TextIOWrapper(archive.open(names[0]),encoding='utf-8-sig',newline='')
        else: stream=file.open(encoding='utf-8-sig',newline='')
        candidates=[];seen=set()
        with stream:
            reader=csv.DictReader(stream)
            if not {'Hotel_Name','Positive_Review','Negative_Review','Reviewer_Score'}<=set(reader.fieldnames or []): raise SystemExit('Incorrect dataset columns.')
            for i,r in enumerate(reader,2):
                if r['Hotel_Name'].strip()!=args.hotel:continue
                pos=r['Positive_Review'].strip(); neg=r['Negative_Review'].strip()
                txt=' '.join(s for s in (pos if pos.lower()!='no positive' else '',neg if neg.lower()!='no negative' else '') if s)
                # Exclude potential identifying text before external model processing; human review still required.
                if len(txt.split())<4 or len(txt)>1500 or sanitize(txt)!=' '.join(txt.split()):continue
                if any(c.isupper() for c in txt[1:] if c.isalpha()) and __import__('re').search(r'\b(?:named|called|manager|receptionist|staff member|thank(?:s| you)?)\s+[A-Z][a-z]+\b',txt):continue
                key=' '.join(txt.lower().split())
                if key in seen:continue
                try: row=normalize_row({'review_text':txt,'rating':r['Reviewer_Score'],'rating_scale':10,'property':'Historical hotel sample','source_row':i,'review_date':r.get('Review_Date','')},1)
                except ValueError:continue
                seen.add(key);candidates.append(row)
        if archive:archive.close()
        if len(candidates)<100:raise SystemExit(f'Only {len(candidates)} eligible rows. Use the full original dataset or another hotel with enough reviews.')
        chosen=random.Random(args.seed).sample(candidates,100);chosen.sort(key=lambda r:int(r['source_row']))
        fields=['review_text','rating','rating_scale','property','source_row','review_date']
        with out.open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(chosen)
        meta.write_text(json.dumps({'dataset': '515K Hotel Reviews Data in Europe','creator':'Jiashen Liu','original_platform':'Booking.com','dataset_url':SOURCE,'license':'CC0 as reported by Microsoft ML for Beginners; verify underlying review redistribution conditions before publishing','license_reference':'https://github.com/microsoft/ML-For-Beginners/blob/main/6-NLP/4-Hotel-Reviews-1/README.md','retrieved_from':retrieved,'input_sha256':h.hexdigest(),'hotel_filter':args.hotel,'display_property':'Historical hotel sample','eligible_count':len(candidates),'sample_count':100,'seed':args.seed,'sampling':'deduplicated eligible text, random sample without replacement, sorted by source row','privacy':'excluded common identifiers and short/long texts; removed nationality, tags and addresses; review free text must be manually checked before external processing','sample_sha256':hashlib.sha256(out.read_bytes()).hexdigest()},indent=2),encoding='utf-8')
        print('Prepared 100 real reviews. Inspect data/reviews.csv for personal details before analysis.')
if __name__=='__main__':main()

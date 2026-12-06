"""Generate and verify the curated sample, without automatically approving publication."""
import argparse,json
from dotenv import load_dotenv
from . import store,research,export
from .llm import Gemini

def main():
    arg=argparse.ArgumentParser();arg.add_argument('--project',default='solar-market');arg.add_argument('--confirm-public-material',action='store_true');arg.add_argument('--export-state',action='store_true');a=arg.parse_args();load_dotenv(research.ROOT/'.env');p=store.get(a.project)
    if not a.export_state:
        if not a.confirm_public_material:raise SystemExit('Review source material first, then pass --confirm-public-material.')
        g=Gemini()
        if not p['evidence']:
            p['evidence']=research.extract(p,g);store.invalidate(p,'Evidence extracted',True);p=store.save(p,p['revision'])
        if not p['claims']:
            p['claims']=research.generate(p,g);store.invalidate(p,'Brief generated');p=store.save(p,p['revision'])
        if not p['verification']:
            p['verification']=research.verify(p,g);p['history'].append(store.event('Claims verified'));p=store.save(p,p['revision'])
    dest=research.ROOT/'evaluation/product_results.json';dest.write_text(json.dumps(p,indent=2),encoding='utf-8');print(f'{len(p["claims"])} claims; {sum(v["status"]=="supported" for v in p["verification"])} supported; approved={p["approved"]}. Saved {dest.name}.')
    if p['approved']:
        out=research.ROOT/'docs';(out/'market-brief.pdf').write_bytes(export.pdf(p));(out/'market-brief.md').write_text(export.markdown(p),encoding='utf-8');print('Approved brief exported to docs/.')
if __name__=='__main__':main()

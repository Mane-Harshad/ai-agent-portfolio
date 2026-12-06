"""Local diagnostic CLI. Use only public or synthetic questions; invokes configured agent."""
import argparse
import json
from backend.main import get_agent

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('question');a=p.parse_args()
    print(json.dumps(get_agent().answer(a.question),ensure_ascii=True,indent=2))
if __name__=='__main__':main()

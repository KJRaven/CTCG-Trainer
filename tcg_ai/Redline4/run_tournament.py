"""Run model self-play (Ollama, Claude or OpenAI) and legal deck evolution."""
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
from agents import make_agent,HeuristicAgent,AgentError,PROVIDERS
from decks import parse,validate
from optimizer import Search
from match import replay
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deck-a',type=Path,default=ROOT/'decks/starter_1.txt');p.add_argument('--deck-b',type=Path,default=ROOT/'decks/starter_2.txt')
    p.add_argument('--mode',choices=list(PROVIDERS)+['heuristic'],default='ollama',help='AI backend: ollama (local), claude (ANTHROPIC_API_KEY), openai (OPENAI_API_KEY), or heuristic (offline)')
    p.add_argument('--model-a', default=None,help='Model name (default depends on --mode)')
    p.add_argument('--model-b', default=None)

    p.add_argument('--url-a', default=None,help='Ollama URL (or OpenAI-compatible base URL)')
    p.add_argument('--url-b', default=None)
    p.add_argument('--rounds',type=int,default=5);p.add_argument('--games',type=int,default=8);p.add_argument('--final-games',type=int,default=16)
    p.add_argument('--seed',type=int,default=1);p.add_argument('--timeout',type=int,default=120);p.add_argument('--change-legends',action='store_true')
    p.add_argument('--output',type=Path);p.add_argument('--validate-only',action='store_true');p.add_argument('--replay',type=Path)
    a=p.parse_args()
    if a.replay:print(json.dumps(replay(json.loads(a.replay.read_text(encoding='utf-8'))),indent=2));return 0
    decks=[parse(path.read_text(encoding='utf-8-sig')) for path in (a.deck_a,a.deck_b)]
    for d in decks:
        r=validate(d);print(d['name'],json.dumps(r))
        if not r['ready']:return 2
    if a.validate_only:return 0
    try:agents=[HeuristicAgent(a.seed),HeuristicAgent(a.seed+1)] if a.mode=='heuristic' else [make_agent(a.mode,a.model_a,a.url_a,a.timeout),make_agent(a.mode,a.model_b,a.url_b,a.timeout)]
    except AgentError as e:p.error(str(e))
    path=a.output or ROOT/'runs'/datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')
    last=[None]
    def progress(s):
        key=(s.get('phase'),s.get('matches'),s.get('status'))
        if key!=last[0]:print(f"{s['status']} | round {s['round']} | {s['matches']} completed games | {s.get('phase','')}",flush=True);last[0]=key
    search=Search(decks,agents,path,{'rounds':a.rounds,'games_per_evaluation':a.games,'final_games':a.final_games,'seed':a.seed,'lock_legends':not a.change_legends},callback=progress)
    state=search.run();print('Results:',path.resolve())
    if state['status']=='completed':print('Best tested deck:',path/'best_deck.txt');return 0
    print(state['phase']);return 1
if __name__=='__main__':raise SystemExit(main())

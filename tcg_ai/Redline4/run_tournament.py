"""Run local model self-play and legal deck evolution."""
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
from agents import OllamaAgent,HeuristicAgent
from decks import parse,validate
from optimizer import Search
from match import replay
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deck-a',type=Path,default=ROOT/'decks/starter_1.txt');p.add_argument('--deck-b',type=Path,default=ROOT/'decks/starter_2.txt')
    p.add_argument('--mode',choices=['ollama','heuristic'],default='ollama')
    p.add_argument('--model-a', default='llama3:8b-instruct-q5_K_M')
    p.add_argument('--model-b', default='llama3:8b-instruct-q5_K_M')

    p.add_argument('--url-a', default='http://192.168.1.200:11434')
    p.add_argument('--url-b', default='http://192.168.1.200:11434')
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
    if a.mode=='ollama' and not (a.model_a and a.model_b):p.error('Specify --model-a and --model-b, or --mode heuristic for offline testing')
    agents=[HeuristicAgent(a.seed),HeuristicAgent(a.seed+1)] if a.mode=='heuristic' else [OllamaAgent(a.model_a,a.url_a,a.timeout),OllamaAgent(a.model_b,a.url_b,a.timeout)]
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

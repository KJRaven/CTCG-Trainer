"""Random-play fuzzing over every supported card. Run: python tests/fuzz.py [games] [first_seed]"""
import random,sys,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from card_catalog import CardCatalog
from coverage import SUPPORTED
from decks import validate
from engine import Game

def random_deck(rng,color,size=40):
    cat=CardCatalog();cards=[c for c in cat.by_id.values() if c['id'] in SUPPORTED and c['color']==color]
    legends=[c for c in cards if c['type']=='Legend'];rng.shuffle(legends);chosen=[];names=set()
    for l in legends:
        if l['base_name'] not in names and len(chosen)<3:chosen.append(l);names.add(l['base_name'])
    if len(chosen)<3:return None
    ram=sum(l['ram'] for l in chosen);pool=[c for c in cards if c['type']!='Legend' and c['ram']<=ram];counts={}
    while sum(counts.values())<size:
        c=rng.choice(pool)
        if counts.get(c['id'],0)<3:counts[c['id']]=counts.get(c['id'],0)+1
    d={'name':'fuzz '+color,'legends':[{'name':l['name'],'count':1} for l in chosen],'units':[],'gears':[],'programs':[]}
    for k,n in counts.items():
        c=cat.by_id[k];d[c['type'].lower()+'s'].append({'name':c['name'],'count':n})
    return d

def play(seed,max_actions=2500):
    rng=random.Random(seed);colors=['Red','Blue','Green','Yellow']
    decks=[]
    while len(decks)<2:
        d=random_deck(rng,rng.choice(colors))
        if d and validate(d)['ready']:decks.append(d)
    g=Game(decks,seed,max_turns=40)
    for _ in range(max_actions):
        actions=g.legal_actions()
        if g.finished or not actions:break
        weights=[0.3 if a['action'] in ('end_turn','end_reactions') else 1 for a in actions]
        g.apply(rng.choices(actions,weights)[0])
    return g

if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 50;start=int(sys.argv[2]) if len(sys.argv)>2 else 0;bad=0
    for seed in range(start,start+n):
        try:g=play(seed)
        except Exception:
            bad+=1;print('seed',seed);traceback.print_exc(limit=-4)
            if bad>=3:break
    print('failures',bad)

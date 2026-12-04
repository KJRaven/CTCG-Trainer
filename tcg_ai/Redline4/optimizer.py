"""Legal, constrained deck search with paired candidate evaluation.
Best means best tested in this run/pool, never a mathematical optimum.
"""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,math,os,random
from card_catalog import CardCatalog
from coverage import SUPPORTED,ENGINE_VERSION,RULES_VERSION
from decks import canonical,validate,require,render,SECTIONS
from match import run_match
from agents import AgentError

def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8');os.replace(tmp,path)

def identity(deck):
    d=canonical(deck);d.pop('name',None)
    return hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()[:16]

def mutations(deck,lock_legends=True):
    cat=CardCatalog();d=canonical(deck);out=[];seen=set()
    for section in SECTIONS:
        if section=='legends' and lock_legends:continue
        for entry in d[section]:
            removed=cat.lookup(entry['name'])
            for slug in sorted(SUPPORTED):
                added=cat.by_id[slug]
                if added['id']==removed['id']:continue
                if (section=='legends')!=(added['type']=='Legend'):continue
                n=deepcopy(d);n[section]=[dict(x,count=x['count']-1) if x['name']==entry['name'] else x for x in n[section]]
                n[section]=[x for x in n[section] if x['count']>0]
                destination=added['type'].lower()+'s';n[destination].append({'name':added['name'],'count':1});n=canonical(n)
                if not validate(n)['ready']:continue
                key=identity(n)
                if key in seen:continue
                seen.add(key);out.append({'remove':removed['name'],'add':added['name'],'deck':n,'id':key})
    return out

def interval(score,n):
    if not n:return [0,1]
    z=1.96;p=score/n;den=1+z*z/n;center=(p+z*z/(2*n))/den;radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(max(0,center-radius),4),round(min(1,center+radius),4)]

class Search:
    def __init__(self,decks,agents,directory,config=None,callback=None,stop=None):
        for d in decks:require(d)
        if len(decks)!=2 or len(agents)!=2:raise ValueError('Two decks and agents required')
        self.current=[canonical(d) for d in decks];self.original=deepcopy(self.current);self.agents=agents;self.path=Path(directory);self.path.mkdir(parents=True,exist_ok=True)
        self.cfg={'rounds':5,'games_per_evaluation':8,'final_games':16,'seed':1,'lock_legends':True,'mutation_menu_size':40,'max_actions':4000,'max_turns':150,**(config or {})}
        for k in ('rounds','games_per_evaluation','final_games','seed','mutation_menu_size','max_actions','max_turns'):
            if type(self.cfg[k]) is not int or self.cfg[k]<0:raise ValueError(k+' must be a non-negative integer')
        if self.cfg['rounds']>10000 or not 2<=self.cfg['games_per_evaluation']<=1000 or not 2<=self.cfg['final_games']<=1000:raise ValueError('Use 2–1000 evaluation games, 0–10000 rounds')
        if self.cfg['max_actions']<1 or self.cfg['max_turns']<1:raise ValueError('Limits must be positive')
        if not 1<=self.cfg['mutation_menu_size']<=200:raise ValueError('Mutation menu size must be 1–200')
        self.callback=callback;self.stop=stop or (lambda:False);self.rng=random.Random(self.cfg['seed']);self.seen=set();self.hall={identity(d):d for d in self.current}
        self.state={'status':'starting','engine':ENGINE_VERSION,'rules':RULES_VERSION,'started_at':datetime.now(timezone.utc).isoformat(),'config':self.cfg,'models':[a.model for a in agents],
                    'round':0,'matches':0,'changes':[],'variants':{},'current_decks':self.current,'latest_events':[],'disclaimer':'Best tested within supported card pool, models and opponents. Not a mathematical optimum. Search changes decks, not model weights.'}
        atomic_json(self.path/'run_config.json',{'config':self.cfg,'decks':self.original,'models':[a.model for a in agents]});self.save()
    def save(self):
        self.state['current_decks']=deepcopy(self.current);self.state['updated_at']=datetime.now(timezone.utc).isoformat();atomic_json(self.path/'status.json',self.state)
        if self.callback:self.callback(deepcopy(self.state))
    def check_stop(self):
        if self.stop():raise InterruptedError('Stopped by user')
    def event(self,event):
        if self.stop():return
        kind=event['type']
        if kind=='thinking':self.state['thinking']={k:event[k] for k in ('player','turn','stage','model')};self.save()
        elif kind=='action':
            self.state['latest_events'].append(event['event']);self.state['latest_events']=self.state['latest_events'][-40:]
        elif kind=='match_started':self.state['latest_events']=[];self.state['match_id']=event['match']['id'];self.state['match_decks']=[d['name'] for d in event['match']['decks']];self.save()
    def evaluate(self,deck,opponent,seeds,label):
        wins=losses=draws=0;records=[]
        for j,seed in enumerate(seeds):
            self.check_stop();self.state['phase']=label;self.state['evaluation_game']=j+1;self.state['evaluation_total']=len(seeds)
            # Alternate seats and independently rotate which model pilots the candidate.
            candidate_seat=j%2;model_for_candidate=(j//2)%2
            ds=[deck,opponent] if candidate_seat==0 else [opponent,deck]
            aa=[None,None];aa[candidate_seat]=self.agents[model_for_candidate];aa[1-candidate_seat]=self.agents[1-model_for_candidate]
            r=run_match(ds,aa,seed,self.cfg['max_actions'],self.cfg['max_turns'],on_event=self.event,stop=self.stop)
            atomic_json(self.path/'matches'/f"{r['id']}.json",r)
            if self.stop() or r['status']=='cancelled':raise InterruptedError('Stopped by user')
            if r['status']!='completed':raise AgentError('Match did not complete; excluded from scoring: '+str(r.get('reason')))
            self.state['matches']+=1;self.state.pop('thinking',None);self.state['last_result']={k:r.get(k) for k in ('id','winner','reason','turns','seconds','action_count')}
            if r['winner'] is None:draws+=1
            elif r['winner']==candidate_seat:wins+=1
            else:losses+=1
            records.append(r['id']);self.save()
        n=len(seeds);score=wins+draws*.5
        return {'wins':wins,'losses':losses,'draws':draws,'games':n,'score':score/n,'interval_95':interval(score,n),'match_ids':records,
                'interval_note':'Wilson-style descriptive interval; draws count half. Correlated/self-play results and repeated selection limit inference.'}
    def run(self):
        self.state['status']='running';self.save()
        try:
            for generation in range(self.cfg['rounds']):
                self.check_stop();self.state['round']=generation+1
                seeds=[self.cfg['seed']+generation*10000+i for i in range(self.cfg['games_per_evaluation'])]
                baseline=self.evaluate(self.current[0],self.current[1],seeds,'Evaluate incumbents')
                losing=0 if baseline['score']<=.5 else 1;other=1-losing
                # Evaluate losing deck in the identical candidate seat/model schedule used for trials.
                base=baseline if losing==0 else self.evaluate(self.current[1],self.current[0],seeds,'Evaluate losing incumbent')
                choices=[m for m in mutations(self.current[losing],self.cfg['lock_legends']) if m['id'] not in self.seen]
                if not choices:self.state['phase']='No untested legal mutations';break
                self.rng.shuffle(choices);choices=choices[:self.cfg['mutation_menu_size']]
                report={'deck':self.current[losing],'opponent':self.current[other],'evaluation':base,'round':generation+1}
                idx=self.agents[losing].propose(report,choices)
                if type(idx) is not int or not 0<=idx<len(choices):raise AgentError('Invalid mutation choice')
                proposal=choices[idx];self.seen.add(proposal['id']);candidate=proposal['deck'];candidate['name']=self.original[losing]['name']+' / r'+str(generation+1)
                require(candidate)
                trial=self.evaluate(candidate,self.current[other],seeds,'Evaluate proposed swap')
                # Promote only on strictly better paired empirical score; no statistical proof claimed.
                accepted=trial['score']>base['score']
                change={'round':generation+1,'slot':losing,'remove':proposal['remove'],'add':proposal['add'],'accepted':accepted,'baseline':base,'candidate':trial,'candidate_id':identity(candidate)}
                self.state['changes'].append(change);self.hall[identity(candidate)]=deepcopy(candidate)
                if accepted:self.current[losing]=candidate
                atomic_json(self.path/'candidates'/f"{identity(candidate)}.json",candidate);self.save()
            # Fresh seeds evaluate finalists against both frozen imported baselines, not only the latest opponent.
            seeds=[self.cfg['seed']+100000000+i for i in range(self.cfg['final_games'])]
            finalists=self.hall
            ranking=[]
            for key,deck in finalists.items():
                evaluations=[self.evaluate(deck,opp,seeds,'Held-out finalist evaluation') for opp in self.original]
                n=sum(e['games'] for e in evaluations);score=sum(e['wins']+.5*e['draws'] for e in evaluations)
                ranking.append({'id':key,'name':deck['name'],'deck':deck,'score':score/n,'games':n,'interval_95':interval(score,n),'evaluations':evaluations})
            ranking.sort(key=lambda r:(-r['score'],r['id']))
            self.state.update(status='completed',phase='Finished',ranking=ranking,best=ranking[0],finished_at=datetime.now(timezone.utc).isoformat())
            (self.path/'best_deck.txt').write_text(render(ranking[0]['deck']),encoding='utf-8');atomic_json(self.path/'best_deck.json',ranking[0]);self.save()
        except InterruptedError as e:self.state.update(status='stopped',phase=str(e));self.save()
        except Exception as e:self.state.update(status='error',phase=type(e).__name__+': '+str(e));self.save()
        return self.state

"""Choice-only agents. A model error never becomes a pass or an invented win."""
import json,random
from card_catalog import CardCatalog
from urllib.request import Request,build_opener,ProxyHandler

GUIDE='''You play Cyberpunk TCG. Choose only one action_id from the provided legal menu.
The engine resolves all rules. You will be asked again after each choice; playing a card does NOT end the turn.
Win with at least 7 Gig dice at the start of your turn (immediately during overtime). Dice COUNT wins, not Street Cred. Street Cred is the sum of values used by abilities.
Sell once per turn to develop reusable resources. Face-down Legends are hidden even from you. Pay by spending ready Eddies or eligible Legends. Preserve useful activated Legends when paying.
Play multiple affordable cards and attack when advantageous. Assess opponent reaction resources and Blockers. Units enter with Lag. Attack targets and effects are already validated by the engine.
Choose strategy, never invent rules, costs, effects, or hidden information. Return exactly {"action_id":"the ID"}.'''
class AgentError(RuntimeError):pass

class OllamaAgent:
    def __init__(self,model,url='http://localhost:11434',timeout=120,retries=3):
        self.model=model;self.url=url.rstrip('/');self.timeout=timeout;self.retries=retries
        self.opener=build_opener(ProxyHandler({}))
    def request(self,prompt):
        payload={'model':self.model,'prompt':prompt,'system':GUIDE,'stream':False,'format':'json','options':{'temperature':0.2,'num_predict':256,'num_ctx':16384}}
        req=Request(self.url+'/api/generate',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        with self.opener.open(req,timeout=self.timeout) as r:return json.loads(r.read())
    def choose(self,observation,actions):
        ids={str(i):a for i,a in enumerate(actions)}
        prompt=json.dumps({'observation':observation,'legal_actions':ids},ensure_ascii=False)
        errors=[]
        for attempt in range(self.retries):
            try:
                response=self.request(prompt+('\nPrevious response invalid. Return one legal action_id only.' if attempt else ''))
                value=json.loads(response['response'])
                if isinstance(value,dict) and set(value)=={'action_id'} and isinstance(value['action_id'],str) and value['action_id'] in ids:return int(value['action_id'])
                errors.append('invalid action_id')
            except Exception as e:errors.append(type(e).__name__+': '+str(e))
        raise AgentError('Model failed '+str(self.retries)+' attempts: '+'; '.join(errors))
    def propose(self,report,mutations):
        cat=CardCatalog()
        def info(name):
            c=cat.lookup(name);return {k:c[k] for k in ('name','type','color','ram','cost','power','sellable','rules_text')}
        menu={str(i):{'remove':info(m['remove']),'add':info(m['add'])} for i,m in enumerate(mutations)}
        prompt=json.dumps({'task':'Choose one legal deck swap to improve the losing deck. Return {"action_id":"..."}. No claim of guaranteed improvement.', 'evaluation':report,'legal_actions':menu})
        for _ in range(self.retries):
            try:
                x=json.loads(self.request(prompt)['response'])
                if isinstance(x,dict) and set(x)=={'action_id'} and isinstance(x['action_id'],str) and x['action_id'] in menu:return int(x['action_id'])
            except Exception:pass
        raise AgentError('Optimizer did not choose a valid mutation')

class HeuristicAgent:
    """Offline smoke-test opponent; not evidence of competitive model quality."""
    model='heuristic'
    def __init__(self,seed=0):self.rng=random.Random(seed)
    def choose(self,o,actions):
        p=o['you'];friendly=o['players'][p];rival=o['players'][1-p]
        cards={c['uid']:c for x in o['players'] for z in ('field','legends') for c in x[z]}
        if isinstance(friendly['hand'],list):cards.update({c['uid']:c for c in friendly['hand']})
        for x in o['players']:
            for c in x['field']+x['legends']:
                for g in c.get('gear',[]):cards[g['uid']]=g
        def score(a):
            k=a['action']
            if k=='go_first':return 10
            if k=='go_second':return 9
            if k=='keep':return 10
            if k=='mulligan':return -10
            if k=='pay':return 10 if a['resource'] in {c['uid'] for c in friendly['eddies']} else 5
            if k=='resolve':return 10
            if k=='roll':return 20-a['sides']/100
            if k=='sell':
                c=cards[a['card']];return 100-(c.get('power') or 0)/5 if len(friendly['eddies'])<12 else -1
            if k=='go_solo':return 85
            if k=='call':return 65
            if k=='activate':return 40
            if k=='play':
                c=cards[a['card']];return 70+(c.get('power') or 0)/2-c['cost']/5 if c['type'] in ('Unit','Gear') else 45-c['cost']/5
            if k=='attack':
                c=cards[a['card']];power=c.get('effective_power',c.get('power',0))
                if a['target']=='gigs':return 60+power if power>0 else -2
                t=cards[a['target']];return 60 if power>=t.get('effective_power',t.get('power',0)) else -5
            if k=='block':
                c=cards[a['card']];att=cards.get((o.get('attack') or {}).get('attacker'),{})
                return 50 if c.get('effective_power',0)>=att.get('effective_power',0) or len(friendly['gigs'])<=2 else -1
            if k=='end_reactions':return 0
            if k=='end_turn':return 0
            if k=='steal':return 10
            if k=='effect':
                x=a['choice'];v=10
                if x.get('skip'):return 0
                if x.get('mode')=='draw':return 20
                target=cards.get(x.get('target'),{})
                v+=target.get('effective_power',target.get('power') or 0)
                return v
            return 1
        return max(range(len(actions)),key=lambda i:(score(actions[i]),self.rng.random()))
    def propose(self,report,mutations):return self.rng.randrange(len(mutations))

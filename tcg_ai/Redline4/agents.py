"""Choice-only agents. A model error never becomes a pass or an invented win."""
import json,os,random,time
from http.client import HTTPException
from card_catalog import CardCatalog
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError

GUIDE='''You play Cyberpunk TCG. Choose only one action_id from the provided legal menu.
The engine resolves all rules. You will be asked again after each choice; playing a card does NOT end the turn.
Win with at least 7 Gig dice at the start of your turn (immediately during overtime). Dice COUNT wins, not Street Cred. Street Cred is the sum of values used by abilities.
Sell once per turn to develop reusable resources. Face-down Legends are hidden even from you. Pay by spending ready Eddies or eligible Legends. Preserve useful activated Legends when paying.
Play multiple affordable cards and attack when advantageous. Assess opponent reaction resources and Blockers. Units enter with Lag. Attack targets and effects are already validated by the engine.
A face-up Legend with a printed cost can be put on the field two ways: "go_solo" enters it ready and able to attack this turn; "play_legend" pays the same printed cost (no Go Solo extras such as Riot Shield's +2) but it enters with Lag and in the orientation it had, so it cannot attack this turn. Prefer go_solo unless play_legend is cheaper or go_solo is not offered. Either way the Legend stops being usable from the Legends area.
Choose strategy, never invent rules, costs, effects, or hidden information. The ID is the number key in legal_actions (such as "0"), never the action name. Return exactly {"action_id":"the ID"}.'''
class AgentError(RuntimeError):pass

class LLMAgent:
    """Shared choose/propose logic. Subclasses implement complete(prompt)->str (JSON text)."""
    retries=3
    def complete(self,prompt):raise NotImplementedError
    def choose(self,observation,actions):
        ids={str(i):a for i,a in enumerate(actions)}
        prompt=json.dumps({'observation':observation,'legal_actions':ids},ensure_ascii=False)
        errors=[]
        for attempt in range(self.retries):
            try:
                value=parse_json(self.complete(prompt+('\nPrevious response invalid. Return one legal action_id only.' if attempt else '')))
                if isinstance(value,dict) and set(value)=={'action_id'} and isinstance(value['action_id'],str) and value['action_id'] in ids:return int(value['action_id'])
                errors.append('invalid action_id')
            except Exception as e:errors.append(type(e).__name__+': '+str(e))
        raise AgentError('Model failed '+str(self.retries)+' attempts: '+'; '.join(errors))
    def propose(self,report,mutations):
        cat=CardCatalog()
        def info(name):
            c=cat.lookup(name);return {k:c[k] for k in ('name','type','color','ram','cost','power','sellable','rules_text')}
        # Match IDs say nothing to a model and push the prompt past an 8K context.
        if 'evaluation' in report:report={**report,'evaluation':{k:v for k,v in report['evaluation'].items() if k not in ('match_ids','interval_note')}}
        menu={str(i):{'remove':info(m['remove']),'add':info(m['add'])} for i,m in enumerate(mutations)}
        prompt=json.dumps({'task':'Choose one legal deck swap to improve the losing deck. Return {"action_id":"..."}. No claim of guaranteed improvement.', 'evaluation':report,'legal_actions':menu})
        errors=[]
        for _ in range(self.retries):
            try:
                x=parse_json(self.complete(prompt))
                if isinstance(x,dict) and set(x)=={'action_id'} and isinstance(x['action_id'],str) and x['action_id'] in menu:return int(x['action_id'])
                errors.append('invalid action_id')
            except Exception as e:errors.append(type(e).__name__+': '+str(e))
        raise AgentError('Optimizer did not choose a valid mutation: '+'; '.join(errors))

def parse_json(text):
    """Parse model output as JSON, tolerating a ```json fence."""
    t=text.strip()
    if t.startswith('```'):t=t.strip('`').split('\n',1)[-1].rsplit('```',1)[0].strip() if '\n' in t else t.strip('`')
    return json.loads(t)

class OllamaAgent(LLMAgent):
    def __init__(self,model,url='http://localhost:11434',timeout=120,retries=3):
        self.model=model;self.url=url.rstrip('/');self.timeout=timeout;self.retries=retries
        self.opener=build_opener(ProxyHandler({}));self.connected=False
    # Waits for a restarting server, about 4 minutes in all.
    DROP_DELAYS=(2,5,10,20,30,60,60,60)
    def request(self,prompt):
        # think=False: thinking models otherwise return empty or whitespace-only replies under a constrained format.
        # Constrain the reply to the menu keys; local models otherwise answer with the action name.
        ids=list(json.JSONDecoder().raw_decode(prompt)[0]['legal_actions'])
        schema={'type':'object','properties':{'action_id':{'type':'string','enum':ids}},'required':['action_id'],'additionalProperties':False}
        payload={'model':self.model,'prompt':prompt,'system':GUIDE,'stream':False,'format':schema,'think':False,'options':{'temperature':0.2,'num_predict':256,'num_ctx':16384}}
        req=Request(self.url+'/api/generate',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        # Only a server that has already answered is waited for, so a wrong URL still fails at once.
        for delay in (*(self.DROP_DELAYS if self.connected else ()),None):
            try:
                with self.opener.open(req,timeout=self.timeout) as r:body=json.loads(r.read())
                self.connected=True;return body
            except (URLError,ConnectionError,HTTPException) as e:
                if delay is None or (isinstance(e,HTTPError) and e.code not in (502,503)):raise
                time.sleep(delay)
    def complete(self,prompt):return self.request(prompt)['response']

class ClaudeAgent(LLMAgent):
    """Anthropic API. Key comes from ANTHROPIC_API_KEY (never stored in the repo)."""
    DEFAULT_MODEL='claude-sonnet-5-5'
    def __init__(self,model=None,timeout=120,retries=3,client=None):
        self.model=model or self.DEFAULT_MODEL;self.timeout=timeout;self.retries=retries
        if client is None:
            try:import anthropic
            except ImportError:raise AgentError('Install the Anthropic SDK: pip install anthropic')
            if not os.environ.get('ANTHROPIC_API_KEY'):raise AgentError('Set the ANTHROPIC_API_KEY environment variable')
            client=anthropic.Anthropic(timeout=timeout)
        self.client=client
    def complete(self,prompt):
        # Thinking tokens count against the cap; a low cap truncates before the answer.
        r=self.client.messages.create(model=self.model,max_tokens=16000,system=GUIDE,messages=[{'role':'user','content':prompt}])
        return ''.join(b.text for b in r.content if b.type=='text')

class OpenAIAgent(LLMAgent):
    """OpenAI API (or an OpenAI-compatible server via base_url). Key from OPENAI_API_KEY."""
    DEFAULT_MODEL=os.environ.get('OPENAI_MODEL','gpt-6.2-sol')
    def __init__(self,model=None,timeout=120,retries=3,client=None,base_url=None):
        self.model=model or self.DEFAULT_MODEL;self.timeout=timeout;self.retries=retries
        if client is None:
            try:import openai
            except ImportError:raise AgentError('Install the OpenAI SDK: pip install openai')
            if not os.environ.get('OPENAI_API_KEY'):raise AgentError('Set the OPENAI_API_KEY environment variable')
            client=openai.OpenAI(timeout=timeout,base_url=base_url or os.environ.get('OPENAI_BASE_URL'))
        self.client=client
    def complete(self,prompt):
        r=self.client.chat.completions.create(model=self.model,max_completion_tokens=16000,response_format={'type':'json_object'},
            messages=[{'role':'system','content':GUIDE},{'role':'user','content':prompt}])
        return r.choices[0].message.content or ''

PROVIDERS=('ollama','claude','openai')
def make_agent(provider,model=None,url=None,timeout=120):
    """Build an agent. Cloud providers read API keys from environment variables only."""
    if provider=='ollama':return OllamaAgent(model or 'llama3:8b-instruct-q5_K_M',url or 'http://localhost:11434',timeout)
    if provider=='claude':return ClaudeAgent(model,timeout)
    if provider=='openai':return OpenAIAgent(model,timeout,base_url=url)
    raise ValueError('Unknown provider: '+str(provider))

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
            if k=='play_legend':
                c=cards[a['card']];return 62+(c.get('power') or 0)/4-c['cost']/5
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

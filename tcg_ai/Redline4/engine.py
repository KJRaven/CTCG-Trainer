"""Deterministic rules authority for the explicit supported card pool.
Rules source: publisher comprehensive rules API, revision 2026-10-29.
Models select choices; they never supply costs, stats or state mutations.
"""
from collections import Counter
from copy import deepcopy
from itertools import combinations
from random import Random
import hashlib,json
from card_catalog import CardCatalog
from decks import require
from coverage import RULES_VERSION,ENGINE_VERSION
from effect_queue import EffectQueue
from cards_ext import CardsExt,BLOCKERS

class RuleError(ValueError):pass

class Game(CardsExt):
    def __init__(self,decks,seed=1,max_turns=150):
        if len(decks)!=2:raise RuleError('Exactly two decks required')
        for d in decks:require(d)
        self.seed=seed;self.rng=Random(seed);self.max_turns=max_turns;self.turn=0
        self.active=self.rng.randrange(2);self.first=None;self.stage='choose_first';self.setup_actor=self.active
        self.players=[];self.winner=None;self.reason=None;self.attack=None;self.flow=[];self.payment=None
        self.pending=EffectQueue(self.active);self.called=[False,False];self.sold=False;self.overtime=False;self.empty_starts=0
        self.known=[set(),set()];self.mods=[];self.programs=[0,0];self.once=set();self.mulligans=0;self.revision=0;self.notices=[]
        cat=CardCatalog();self.names=[d.get('name','Deck') for d in decks]
        for owner,d in enumerate(decks):
            p={k:[] for k in ('deck','hand','legends','field','trash','eddies','removed','resolving','gigs')};p['fixer']=[4,6,8,10,12,20]
            serial=0
            for section in ('legends','units','gears','programs'):
                for e in d.get(section,[]):
                    definition=cat.lookup(e['name'])
                    for _ in range(e['count']):
                        c={k:deepcopy(definition[k]) for k in ('id','name','type','color','cost','power','ram','sellable','rules_text','classifications','ability_markers','go_solo')}
                        c.update(uid=f'{owner}:{self.rng.getrandbits(96):024x}',owner=owner,ready=True,face_up=section!='legends',lag=False,gear=[])
                        serial+=1;p['legends' if section=='legends' else 'deck'].append(c)
            self.rng.shuffle(p['deck']);self.rng.shuffle(p['legends']);self.players.append(p)
        self.card_ids={c['uid'] for p in self.players for z in ('deck','legends') for c in p[z]}
    @property
    def finished(self):return self.reason is not None
    def result(self):return {'winner':self.winner,'reason':self.reason,'turns':self.turn,'seed':self.seed,'engine':ENGINE_VERSION,'rules':RULES_VERSION,'status':'completed' if self.reason in ('seven_gigs','overtime','deck_out','concede','tie') else 'incomplete'}
    def card(self,uid):
        for i,p in enumerate(self.players):
            for z in ('field','legends','hand','deck','trash','eddies','removed','resolving'):
                for c in p[z]:
                    if c['uid']==uid:return c,i,z,None
                    for g in c['gear']:
                        if g['uid']==uid:return g,i,z,c
        return None,None,None,None
    def unit(self,uid):
        c,p,z,host=self.card(uid);return c if z=='field' and host is None else None
    def faceups(self,p):return self.players[p]['field']+[c for c in self.players[p]['legends'] if c['face_up']]
    def gigs(self):return [(p,g) for p in range(2) for g in self.players[p]['gigs']]
    def gig(self,uid):return next(((p,g) for p,g in self.gigs() if g['uid']==uid),(None,None))
    def cred(self,p):return sum(g['value'] for g in self.players[p]['gigs']) if self.players[p]['gigs'] else -1  # -1 is Null Street Cred (rule 5.11.4): below 0, neither even nor odd
    def pairs(self,p):return sum(n//2 for n in Counter(g['value'] for g in self.players[p]['gigs']).values())
    def minimum(self,p):return sum(g['value']==1 for g in self.players[p]['gigs'])
    def has(self,c,slug):return c['id']==slug or any(g['id']==slug for g in c['gear'])
    def power(self,c,fighting=False):
        value=(c['power'] or 0)+sum(g['power'] or 0 for g in c['gear'])
        value+=sum(m['amount'] for m in self.mods if m['kind']=='power' and m['uid']==c['uid'])
        value+=self.ext_power(c,fighting)
        return max(0,value)
    def blocked_flag(self,c,kind):return any(m['kind']==kind and m['uid']==c['uid'] for m in self.mods)
    def blocker(self,c):return c['id'] in ('secondhand-bombus','corpo-security','goro-takemura-hands-unclean') or c['id'] in BLOCKERS or self.blocked_flag(c,'blocker') or any(g['id'] in ('mandibular-upgrade','riot-shield') for g in c['gear'])
    def adrenaline(self,c,p,target):
        if c.get('went_solo') or c['id'] in ('riding-nomad','modded-kusanagi') or self.blocked_flag(c,'adrenaline'):return True
        if target!='gigs' and self.blocked_flag(c,'adrenaline_units'):return True
        if self.has(c,'adrenaline-converter') and len(self.players[1-p]['gigs'])>=len(self.players[p]['gigs'])+2:return True
        if c['id']=='sandayu-oda-hanako-s-guardian' and target!='gigs':return True
        return c['id']=='nadia-fighting-through-grief' and target=='gigs' and len(self.players[1-p]['gigs'])>len(self.players[p]['gigs'])
    def can_attack(self,c,p,target,declaring=True):
        if declaring and not c['ready']:return False
        if c['id'] in ('corpo-security','misty-olszewski-mender-of-broken-spirits') or self.blocked_flag(c,'no_attack'):return False
        if c['id']=='jacked-in-voodoo-boy' and not self.programs[p]:return False
        if c['lag']:
            if any(x['id']=='maxtac-suppression-team' for x in self.players[1-p]['field']):return False
            if not self.adrenaline(c,p,target):return False
        if target=='gigs':return c['id']!='ruthless-lowlife' and bool(self.players[1-p]['gigs'])
        t=self.unit(target);return t is not None and self.card(target)[1]==1-p and (not t['ready'] or self.can_hit_ready(c,p,t))
    def ready_resources(self,p):
        return [c for c in self.players[p]['eddies'] if c['ready']]+[c for c in self.players[p]['legends'] if c['ready'] and (not c['face_up'] or c['sellable'])]
    def cost(self,c,p,solo=False):
        n=c['cost']
        if n is None:return None
        if solo:n+=2*sum(g['id']=='riot-shield' for x in self.faceups(1-p) for g in x['gear'])
        if c['id']=='maxtac-heavy':n=max(1,n-len(self.players[1-p]['field']))
        if c['id']=='nocturne-op55-n1' and not self.players[p]['fixer']:n=1
        if not solo:n=self.ext_cost(c,p,n)
        if solo:n=max(1,n-sum(m['amount'] for m in self.mods if m['kind']=='solo_discount' and m['uid']==c['uid']))
        return n
    def enqueue(self,p,op,source=None,**data):self.pending.add(p,op,source=source,**data)
    def task(self,p,op,**d):return dict(p=p,op=op,**d)
    def draw(self,p,n=1):
        for _ in range(n):
            if self.finished:return
            if not self.players[p]['deck']:self.winner=1-p;self.reason='deck_out';return
            self.players[p]['hand'].append(self.players[p]['deck'].pop())
    def spend(self,c,p):
        if not c['ready']:raise RuleError('Cannot spend a spent resource')
        c['ready']=False
        for g in c['gear']:
            if g['id']=='netwatch-netdriver':self.enqueue(p,'draw',source=c,n=1)
            if g['id']=='zetatech-faceplate':self.enqueue(p,'adjust',source=c,low=-1,high=1,follow='faceplate')
        self.ext_spent(c,p)
    def add_mod(self,kind,uid,amount=0,until=None):self.mods.append(dict(kind=kind,uid=uid,amount=amount,until=until))
    def defeat(self,c,p,fight=False,force=False):
        if c is None:return
        if fight and self.blocked_flag(c,'fight_protect'):return
        found,controller,z,host=self.card(c['uid'])
        if z not in ('field','legends'):return
        if host is None and not force and c['type']=='Unit' and any(x['id']=='jackie-welles-mama-s-favorite' and x['uid']!=c['uid'] for x in self.faceups(controller)) and self.ready_resources(controller):
            self.enqueue(controller,'jackie_prompt',source=c);return
        if host is None:
            dead=next((g for g in c['gear'] if g['id']=='deadman-transmitter'),None)
            if dead is not None:self.defeat(dead,controller);return
        if host is not None:host['gear'].remove(c);self.players[c['owner']]['trash'].append(c);return
        snapshot=deepcopy(c);self.players[controller][z].remove(c)
        self.mods=[m for m in self.mods if m['uid']!=c['uid']]
        gear=c['gear'];c['gear']=[]
        for g in gear:self.players[g['owner']]['trash'].append(g)
        self.players[c['owner']]['removed' if c['type']=='Legend' else 'trash'].append(c)
        # Newer rules resolve fight/defeat triggers after the fight.
        if snapshot['id']=='dexter-deshawn-one-last-chance':self.enqueue(controller,'dexter_defeated',source=snapshot)
        self.ext_defeated(snapshot,controller)
    def bottom(self,c):
        if c is None:return
        _,p,z,host=self.card(c['uid'])
        if z not in ('field','legends'):return
        self.mods=[m for m in self.mods if m['uid']!=c['uid']]
        if host:host['gear'].remove(c);cards=[c]
        else:
            self.players[p][z].remove(c);cards=[c]+c['gear'];c['gear']=[]
        groups={0:[],1:[]}
        for x in cards:
            if x['type']=='Legend':self.players[x['owner']]['removed'].append(x)
            else:
                x.update(ready=True,face_up=True,lag=False);groups[x['owner']].append(x)
        for owner,items in groups.items():self.rng.shuffle(items);self.players[owner]['deck'][0:0]=items
    def swap(self,a,b,actor=None):
        pa,ga=self.gig(a);pb,gb=self.gig(b)
        if ga is None or gb is None or pa==pb:return
        self.ext_gig_changed(actor,[pa,pb])
        self.players[pa]['gigs'].remove(ga);self.players[pb]['gigs'].remove(gb);self.players[pa]['gigs'].append(gb);self.players[pb]['gigs'].append(ga);self.check_win()
    def adjust(self,uid,value,actor=None):
        owner,g=self.gig(uid)
        if g is not None and 1<=value<=g['sides']:
            g['value']=value;self.ext_gig_changed(actor,[owner])
    def begin_payment(self,p,a,cost):
        if cost is None or len(self.ready_resources(p))<cost:raise RuleError('Unaffordable action')
        if cost:self.payment={'p':p,'remaining':cost,'action':deepcopy(a)}
        else:self.execute_paid(p,a)
    def actor(self):
        if self.stage in ('choose_first','mulligan'):return self.setup_actor
        if self.payment:return self.payment['p']
        if self.flow:return self.flow[0]['p']
        if self.pending.pending:return self.pending.player()
        if self.stage=='react':return 1-self.active
        return self.active
    def legal_actions(self):
        self.advance()
        if self.finished:return []
        p=self.actor()
        if self.stage=='choose_first':return [{'action':'go_first'},{'action':'go_second'}]
        if self.stage=='mulligan':return [{'action':'keep'},{'action':'mulligan'}]
        if self.payment:return [{'action':'pay','resource':c['uid']} for c in self.ready_resources(p)]
        if self.flow:return [dict(action='effect',choice=x) for x in self.task_choices(self.flow[0])]
        if self.pending.pending:
            return [{'action':'resolve','effect':e['id']} for e in self.pending.choices()]
        if self.stage=='roll':
            ds=self.players[p]['fixer'];return [{'action':'roll','sides':d} for d in ds if d!=20 or len(ds)==1]
        if self.stage=='steal':
            c=self.unit(self.attack['attacker']);n=self.power(c)//10+1 if self.power(c)>0 else 0
            n=max(0,n-sum(m['amount'] for m in self.mods if m['kind']=='steal_less' and m['uid']==c['uid']))
            gs=self.steal_pool(p,c);n=min(n,len(gs))
            return [{'action':'steal','gigs':list(x)} for x in combinations([g['uid'] for g in gs],n)]
        out=[];resources=len(self.ready_resources(p))
        if self.stage=='main':
            out.append({'action':'end_turn'})
            if not self.sold:out += [{'action':'sell','card':c['uid']} for c in self.players[p]['hand'] if c['sellable']]
            for c in self.players[p]['field']:
                for target in [u['uid'] for u in self.players[1-p]['field']]+['gigs']:
                    if self.can_attack(c,p,target):out.append({'action':'attack','card':c['uid'],'target':target})
            for c in self.players[p]['legends']:
                if not c['face_up']:continue
                if c['go_solo'] and self.cost(c,p,True)<=resources:out.append({'action':'go_solo','card':c['uid'],'cost':self.cost(c,p,True)})
                # CR 4.5 / Rules FAQ: any face-up Legend with a numeric cost may be played to the field by paying that cost (Lag, same orientation).
                if c['cost'] is not None and self.cost(c,p)<=resources:out.append({'action':'play_legend','card':c['uid'],'cost':self.cost(c,p)})
            for c in self.faceups(p):
                if not c['ready'] or (c in self.players[p]['field'] and c['lag']):continue
                if c['id']=='muamar-reyes-el-capita-n' or c['id']=='hanako-arasaka-daughter-of-the-emperor' and self.players[0]['gigs'] and self.players[1]['gigs']:out.append({'action':'activate','card':c['uid']})
            out+=self.ext_abilities(p,False)
            forced=self.forced_units(p)
            if any(a['action']=='attack' and a['card'] in forced for a in out):out=[a for a in out if a['action']!='end_turn']
        elif self.stage=='react':
            out.append({'action':'end_reactions'})
            if not self.unblockable(self.unit(self.attack['attacker'])):out += [{'action':'block','card':c['uid']} for c in self.players[p]['field'] if c['ready'] and self.blocker(c) and c['uid']!=self.attack['target']]
            out+=self.ext_abilities(p,True)
        else:raise RuleError('Unexpected stage '+self.stage)
        if not self.called[p] and (resources>=1 or self.stage=='main' and p==self.active and any(u['id']=='panam-palmer-strength-through-family' for u in self.players[p]['field'])):
            free=self.stage=='main' and p==self.active and any(u['id']=='panam-palmer-strength-through-family' for u in self.players[p]['field'])
            out += [{'action':'call','card':c['uid'],'cost':0 if free else 1} for c in self.players[p]['legends'] if not c['face_up']]
        for c in self.players[p]['hand']:
            if self.stage=='react' and not (c['type']=='Program' and 'Quick' in c['ability_markers']):continue
            cost=self.cost(c,p)
            if cost is None or cost>resources:continue
            targets=[None] if c['type']!='Gear' else [u['uid'] for u in self.faceups(p)]
            for target in targets:out.append({'action':'play','card':c['uid'],'target':target,'cost':cost})
        return out
    def apply(self,a):
        options=self.legal_actions()
        if a not in options:raise RuleError('Action is not legal in this state')
        trial=deepcopy(self);trial._apply(a);trial.advance();trial.check();trial.revision+=1;self.__dict__.update(trial.__dict__)
    def _apply(self,a):
        p=self.actor();kind=a['action']
        if kind in ('go_first','go_second'):
            self.first=p if kind=='go_first' else 1-p;self.active=self.first;self.setup_actor=self.first;self.pending.active=self.first
            for c in self.players[self.first]['legends'][:2]:c['ready']=False
            for owner in range(2):self.draw(owner,6)
            self.stage='mulligan';return
        if kind in ('mulligan','keep'):
            if kind=='mulligan':
                self.players[p]['deck']+=self.players[p]['hand'];self.players[p]['hand']=[];self.rng.shuffle(self.players[p]['deck']);self.draw(p,6)
            self.mulligans+=1
            if self.mulligans==2:self.start_turn()
            else:self.setup_actor=1-p
            return
        if kind=='pay':
            c,owner,_,_=self.card(a['resource']);self.spend(c,p);self.payment['remaining']-=1
            if self.payment['remaining']==0:
                action=self.payment['action'];self.payment=None;self.execute_paid(p,action)
            return
        if kind=='resolve':
            e=self.pending.take(p,a['effect']);self.flow=[self.task(p,e['kind'],source=e['source'],**e['data'])];return
        if kind=='effect':
            t=self.flow.pop(0);self.resolve_task(t,a['choice']);return
        if kind=='roll':
            d=a['sides'];self.players[p]['fixer'].remove(d);g={'uid':f'g{p}:{d}','sides':d,'value':self.rng.randint(1,d)};self.players[p]['gigs'].append(g);self.stage='main';self.ext_rolled(p,g);return
        if kind=='sell':
            c,_,_,_=self.card(a['card']);self.players[p]['hand'].remove(c);c.update(face_up=False,ready=True);self.players[p]['eddies'].append(c);self.sold=True;self.notices.append({'turn':self.turn,'player':p,'action':'sell','name':c['name']});return
        if kind in ('call','play','go_solo','play_legend'):self.begin_payment(p,a,a['cost']);return
        if kind=='ability':
            src,_,_,host=self.card(a['card']);self.spend(host or src,p);self.begin_payment(p,a,a['cost']);return
        if kind=='activate':
            c,_,_,_=self.card(a['card']);self.spend(c,p)
            self.flow=[self.task(p,'adjust',low=-1,high=1,mandatory=True)] if c['id']=='muamar-reyes-el-capita-n' else [self.task(p,'swap')];return
        if kind=='attack':
            c=self.unit(a['card']);self.attack={'attacker':c['uid'],'target':a['target']};self.spend(c,p);self.stage='attack_triggers';self.ext_attacked(p,c)
            if c['id']=='swordwise-huscle':self.enqueue(p,'conditional_draw',source=c,condition='swordwise')
            if c['id']=='dexter-deshawn-one-last-chance':self.enqueue(p,'adjust',source=c,low=-1,high=1)
            if c['id']=='goro-takemura-losing-his-way':self.enqueue(p,'goro_power',source=c)
            return
        if kind=='block':
            c=self.unit(a['card']);self.spend(c,p);self.attack['target']=c['uid'];self.ext_blocked(p,c);return
        if kind=='end_reactions':
            if self.attack['target']=='gigs':self.stage='steal'
            else:self.fight()
            return
        if kind=='steal':
            c=self.unit(self.attack['attacker']);self.stage='attack_end';self.push(*self.steal_tasks(p,c,a['gigs']));return
        if kind=='end_turn':
            self.stage='ending'
            for c in self.faceups(p):
                for g in c['gear']:
                    if g['id']=='sandevistan':self.enqueue(p,'ready',source=c,target=c['uid'])
                if c['id']=='maxtac-squadron':self.enqueue(p,'squadron_end',source=c)
            self.ext_end_turn(p)
            return
        raise RuleError('Unimplemented action '+kind)
    def execute_paid(self,p,a):
        if a['action']=='effect_paid':self.call_then(a['task'],True);return
        if a['action']=='ability':self.run_ability(p,a);return
        c,_,zone,_=self.card(a['card'])
        if a['action']=='call':
            c['face_up']=True;self.called[p]=True
            if c['id']=='muamar-reyes-el-capita-n':self.enqueue(p,'muamar_call',source=c)
            if c['id']=='lucyna-kushinada-fresh-beginnings':self.enqueue(p,'lucyna_call',source=c)
            self.ext_called(p,c)
            return
        if a['action']=='go_solo':
            self.players[p]['legends'].remove(c);c.update(ready=True,lag=True,face_up=True,went_solo=True);self.players[p]['field'].append(c)
        elif a['action']=='play_legend':
            # CR 4.5.1/4.5.2: enters the field with Lag, in the orientation it had in the Legends area (a Legend spent to help pay stays spent).
            self.players[p]['legends'].remove(c);c.update(lag=True,face_up=True);self.players[p]['field'].append(c)
        elif c['type']=='Unit':self.players[p]['hand'].remove(c);c.update(ready=True,lag=True,face_up=True);self.players[p]['field'].append(c)
        elif c['type']=='Gear':
            host,owner,z,_=self.card(a['target'])
            if host is None or owner!=p or z not in ('field','legends'):raise RuleError('Gear target vanished')
            self.players[p]['hand'].remove(c);host['gear'].append(c);self.ext_gear_played(p,c);return
        elif c['type']=='Program':
            self.players[p]['hand'].remove(c);self.players[p]['resolving'].append(c);self.programs[p]+=1
            self.mods=[m for m in self.mods if not (m['kind']=='program_discount' and m['uid']==str(p))];self.ext_program_played(p,c)
            self.flow=self.program_tasks(p,c)+[self.task(p,'finish_program',uid=c['uid'])];return
        self.on_play(p,c)
    def on_play(self,p,c):
        slug=c['id']
        if slug=='adam-smasher-ender-of-legends':self.enqueue(p,'defeat',source=c,side=1-p)
        if slug=='field-operator':self.enqueue(p,'conditional_draw',source=c,condition='even')
        if slug=='delamain-rideshare-ai':self.enqueue(p,'draw',source=c,n=2)
        if slug=='valentino-street-racer':self.enqueue(p,'adrenaline',source=c)
        if slug=='maxtac-av':self.enqueue(p,'swap',source=c,optional=True)
        if slug=='minotaur':self.enqueue(p,'minotaur',source=c)
        if slug=='sandayu-oda-hanako-s-guardian':self.enqueue(p,'oda',source=c)
        if slug=='dexter-deshawn-one-last-chance':self.enqueue(p,'adjust',source=c,low=-1,high=1)
        self.ext_on_play(p,c)
    def program_tasks(self,p,c):
        slug=c['id'];t=lambda op,**kw:self.task(p,op,source=deepcopy(c),**kw)
        if slug=='afterparty-at-lizzie-s':return [t('adjust',low=-1,high=1,follow='afterparty')]
        if slug=='industrial-assembly':return [t('adjust',low=0,high=4,follow='industrial')]
        if slug=='trust-no-one':return [t('adjust',low=-3,high=0,follow='trust')]
        if slug=='peace-offering':return [t('set_gig',follow='peace')]
        if slug=='floor-it':return [t('power',side=1-p,amount=-1),t('draw',n=1)]
        if slug=='corporate-surveillance':return [t('spend_unit',side=1-p,max_cost=4)]
        if slug=='memory-relapse':return [t('spend_unit',side=1-p,lock=True),t('conditional_draw',condition='even')]
        if slug=='take-control':return [t('take_control')]
        if slug=='detonate':return [t('detonate')]
        if slug=='wild-in-the-streets':return [t('defeat',side=None,spent=True)]
        if slug=='bootleg-black-sapphire-show':return [t('bootleg')]
        if slug=='les-e-le-mens':return [t('bottom_lowest')]
        if slug=='don-t-fear-the-reaper':return [t('spend_all',side=1-p),t('defeat',side=None,spent=True)]
        if slug=='chrome-reverie':return [t('no_attack',side=1-p),t('free_call_if_min')]
        if slug=='nocturne-op55-n1':return [t('nocturne')]
        if slug=='pyramid-song':return [t('pyramid')]
        if slug=='towerfall':return [t('towerfall')]
        if slug=='safety-override':return [self.pick(p,'units','safety_set',side=p)]
        if slug=='reboot-optics':return [t('reboot')]
        return self.ext_program_tasks(p,c)
    def task_choices(self,t):
        p=t['p'];op=t['op'];units=lambda side:[c for i in range(2) if side is None or i==side for c in self.players[i]['field']]
        if op=='adjust':
            result=[{'gig':g['uid'],'value':g['value']+d} for q,g in self.gigs() if t.get('side') in (None,q) and ('only' not in t or g['uid'] in t['only']) for d in range(t['low'],t['high']+1) if d!=0 and 1<=g['value']+d<=g['sides']]
            if not t.get('mandatory') or not result:result.append({'skip':True})
            return result
        if op=='set_gig':return [{'skip':True}]+[{'gig':g['uid'],'value':h['value']} for pg,g in self.gigs() for ph,h in self.gigs() if g['uid']!=h['uid'] and (not t.get('cross') or pg!=ph) and 1<=h['value']<=g['sides']]
        if op=='swap':return ([{'skip':True}] if t.get('optional') else [])+[{'a':g['uid'],'b':h['uid']} for g in self.players[p]['gigs'] for h in self.players[1-p]['gigs']]
        if op=='muamar_call':return [{'mode':'draw'}]+[{'mode':'protect','target':c['uid']} for c in self.players[p]['field']]+([{'mode':'protect','target':None}] if not self.players[p]['field'] else [])
        if op in ('defeat','power','spend_unit','no_attack'):
            cs=units(t.get('side'))
            if t.get('spent'):cs=[c for c in cs if not c['ready']]
            if 'max_cost' in t:cs=[c for c in cs if c['cost'] is not None and c['cost']<=t['max_cost']]
            if 'max_power' in t:cs=[c for c in cs if self.power(c)<=t['max_power']]
            return [{'target':c['uid']} for c in cs]
        if op=='adrenaline':return [{'target':c['uid']} for c in self.players[p]['field'] if c['uid']!=t['source']['uid'] and c['cost'] is not None and c['cost']<=5]
        if op=='take_control':return [{'target':c['uid']} for c in self.players[1-p]['field']]
        if op=='detonate':return [{'target':g['uid']} for c in self.faceups(1-p) for g in c['gear'] if g['power'] is not None and g['power']<=2]
        if op=='bottom_lowest':
            cs=self.players[1-p]['field'];v=min((self.power(c) for c in cs),default=-1)
            return [{'target':c['uid']} for c in cs if self.power(c)==v]
        if op=='bottom_zero':return [{'target':c['uid']} for c in self.players[1-p]['field'] if self.power(c)==0]
        if op=='ready_legend':return [{'target':c['uid']} for c in self.faceups(p) if c['type']=='Legend']
        if op=='oda_choose':
            cs=self.players[1-p]['field'];n=min(t['n'],len(cs))
            return [{'targets':list(x)} for x in combinations([c['uid'] for c in cs],n)]
        if op=='free_call':return self.c_free_call(t)
        if op=='nocturne':return [{'mode':mode} for mode in ('draw','lock','discount')]
        if op=='solo_discount':return [{'target':c['uid']} for c in self.faceups(p) if c['type']=='Legend']
        if op in ('pyramid','towerfall'):return [{'mode':'power'},{'mode':'bottom'}]
        fn=getattr(self,'c_'+op,None)
        return fn(t) if fn else []
    def resolve_task(self,t,x):
        p=t['p'];op=t['op'];uid=x.get('target');c=self.card(uid)[0] if uid is not None else None
        if op in ('adjust','set_gig'):
            if not x.get('skip'):self.adjust(x['gig'],x['value'],p)
            self.follow(p,t.get('follow'))
            if t.get('then'):self.call_then(t,None if x.get('skip') else self.gig(x['gig'])[1])
        elif op=='swap':
            if not x.get('skip'):self.swap(x['a'],x['b'],p)
        elif op=='muamar_call':
            if x['mode']=='draw':self.draw(p)
            elif c is not None:self.add_mod('fight_protect',c['uid'])
        elif op=='defeat':
            if c:self.defeat(c,self.card(uid)[1])
        elif op=='power':
            if c:self.add_mod('power',c['uid'],t['amount'])
        elif op=='spend_unit':
            if c:
                if c['ready']:self.spend(c,self.card(uid)[1])
                if t.get('lock'):self.add_mod('no_ready',c['uid'],until=p)
        elif op=='no_attack':
            if c:self.add_mod('no_attack',c['uid'],until=p)
        elif op=='adrenaline':
            if c:self.add_mod('adrenaline',c['uid'])
        elif op=='take_control':
            if c:
                self.add_mod('steal_less',c['uid'],1)
                if {v.casefold() for v in c['classifications']} & {'ai','drone','vehicle'}:self.draw(p)
        elif op=='detonate':
            if c:self.defeat(c,self.card(uid)[1])
        elif op in ('bottom_lowest','bottom_zero'):self.bottom(c)
        elif op=='ready_legend':
            if c and not self.blocked_flag(c,'no_ready'):c['ready']=True
        elif op=='oda_choose':
            for target in x['targets']:
                u=self.unit(target)
                if u is not None and u['ready']:self.spend(u,1-p)
        elif op=='free_call':
            if not x.get('skip'):
                self.execute_paid(p,{'action':'call','card':x['target']})
        elif op=='nocturne':
            if x['mode']=='draw':self.draw(p,2)
            else:self.flow.insert(0,self.task(p,'no_attack',side=None) if x['mode']=='lock' else self.task(p,'solo_discount'))
        elif op=='solo_discount':
            if c:self.add_mod('solo_discount',c['uid'],2)
        elif op in ('pyramid','towerfall'):
            self.flow[0:0]=self.modal_tasks(p,op,x['mode'])
        elif hasattr(self,'r_'+op):getattr(self,'r_'+op)(t,x)
        else:raise RuleError('Unknown choice effect '+op)
    def follow(self,p,kind):
        if kind=='faceplate' and len({g['value'] for g in self.players[p]['gigs']})>=3:self.draw(p)
        if kind=='afterparty' and len({g['value'] for g in self.players[p]['gigs']})>=2:self.draw(p)
        if kind=='industrial' and any(g['value']>=8 for g in self.players[p]['gigs']):self.draw(p)
        if kind=='trust' and self.minimum(p):self.draw(p)
        if kind=='peace' and self.pairs(p):self.draw(p)
    def modal_tasks(self,p,op,mode):
        if op=='pyramid':return [self.task(p,'power',side=1-p,amount=-4)] if mode=='power' else [self.task(p,'bottom_zero')]
        return [self.task(p,'power_all',side=1-p,amount=-5)] if mode=='power' else [self.task(p,'bottom_all_zero',side=1-p)]
    def auto_task(self,t):
        p=t['p'];op=t['op'];source=t.get('source')
        if op=='draw':self.draw(p,t.get('n',1))
        elif op=='hanako_start':self.draw(p,self.pairs(p))
        elif op=='dexter_defeated':
            if self.cred(p)>=0 and self.cred(1-p)>=0 and abs(self.cred(p)-self.cred(1-p))>=10:self.draw(p,2)
        elif op=='squadron_end':
            current=self.unit(source['uid']) or source
            if not current['ready']:self.flow.insert(0,self.task(p,'ready_legend'))
        elif op=='defeat_fixed':
            c=self.unit(t['target'])
            if c is not None:self.defeat(c,self.card(c['uid'])[1])
        elif op=='conditional_draw':
            condition=t['condition']
            if condition=='even' and self.cred(p)>=0 and self.cred(p)%2==0:self.draw(p)
            if condition=='swordwise':
                current=self.unit(source['uid']) or source
                if self.power(current)>=5:self.draw(p)
        elif op=='lucyna_call':self.draw(p,2 if self.minimum(p)>=2 else 1)
        elif op=='goro_power':
            legends=self.players[p]['legends']+[c for c in self.players[p]['field'] if c['type']=='Legend']
            if legends and all(c['face_up'] for c in legends) and self.unit(source['uid']):self.add_mod('power',source['uid'],5)
        elif op=='minotaur':
            if self.cred(p)>self.cred(1-p):self.flow.insert(0,self.task(p,'defeat',side=1-p,max_power=5))
        elif op=='oda':self.flow.insert(0,self.task(p,'oda_choose',n=self.pairs(p)))
        elif op=='ready':
            c=self.unit(t['target']) or (self.card(t['target'])[0] if self.card(t['target'])[2]=='legends' else None)
            if c and not self.blocked_flag(c,'no_ready'):c['ready']=True
        elif op=='finish_program':
            c,_,_,_=self.card(t['uid']);self.players[p]['resolving'].remove(c)
            if t.get('bottom'):c.update(ready=True,face_up=True);self.players[c['owner']]['deck'].insert(0,c)
            else:self.players[p]['trash'].append(c)
        elif op=='bootleg':
            if self.players[p]['deck']:
                # Rule 11.12.2.2: selling via an effect is not the 'Sell for Turn' action, so self.sold is untouched.
                c=self.players[p]['deck'].pop();c.update(face_up=False,ready=True);self.players[p]['eddies'].append(c)
            if {g['value']%2 for g in self.players[p]['gigs']}=={0,1}:self.draw(p,2)
        elif op=='spend_all':
            for c in self.players[t['side']]['field']:
                if c['ready']:self.spend(c,t['side'])
        elif op=='free_call_if_min':
            if self.minimum(p) and not self.called[p]:self.flow.insert(0,self.task(p,'free_call'))
        elif op=='power_all':
            for c in self.players[t['side']]['field']:self.add_mod('power',c['uid'],t['amount'])
        elif op=='bottom_all_zero':
            cards=[c for c in self.players[t['side']]['field'] if self.power(c)==0]
            # Randomize the whole moved group together, including all equipped Gear.
            moved={i:[] for i in range(2)}
            for c in cards:
                before={i:len(self.players[i]['deck']) for i in range(2)};self.bottom(c)
                for i in range(2):
                    n=len(self.players[i]['deck'])-before[i]
                    if n:moved[i]+=self.players[i]['deck'][:n];del self.players[i]['deck'][:n]
            for i,xs in moved.items():self.rng.shuffle(xs);self.players[i]['deck'][0:0]=xs
        elif op=='reboot':self.add_mod('reboot',str(1-p))
        else:
            fn=getattr(self,'x_'+op,None)
            if fn is None:return False
            fn(t)
        return True
    def advance(self):
        for _ in range(10000):
            if self.finished or self.payment or self.stage in ('choose_first','mulligan'):return
            if self.flow:
                t=self.flow[0]
                if t['op']=='pyramid' and any(g['sides']==4 and g['value']==1 for g in self.players[t['p']]['gigs']):
                    self.flow.pop(0);self.flow[0:0]=self.modal_tasks(t['p'],'pyramid','power')+self.modal_tasks(t['p'],'pyramid','bottom');continue
                if t['op']=='towerfall' and self.cred(t['p'])<self.cred(1-t['p']):
                    self.flow.pop(0);self.flow[0:0]=self.modal_tasks(t['p'],'towerfall','power')+self.modal_tasks(t['p'],'towerfall','bottom');continue
                # Pop automatic operations before executing so newly inserted steps stay first.
                auto={'dexter_defeated','squadron_end','hanako_start','defeat_fixed','draw','conditional_draw','lucyna_call','goro_power','minotaur','oda','ready','finish_program','bootleg','spend_all','free_call_if_min','power_all','bottom_all_zero','reboot'}
                if t['op'] in auto or hasattr(self,'x_'+t['op']):self.flow.pop(0);self.auto_task(t);continue
                if self.task_choices(t):return
                if hasattr(self,'c_'+t['op']):self.flow.pop(0);self.fizzle(t);continue
                if t['op'] not in {'adjust','set_gig','swap','defeat','power','spend_unit','no_attack','adrenaline','take_control','detonate','bottom_lowest','bottom_zero','ready_legend','solo_discount'}:raise RuleError('Unknown or empty mandatory effect '+t['op'])
                self.flow.pop(0)
                if t['op'] in ('adjust','set_gig'):self.follow(t['p'],t.get('follow'))
                continue
            if self.pending.pending:return
            self.pending.player()
            if self.attack and (self.unit(self.attack['attacker']) is None or (self.attack['target']!='gigs' and self.unit(self.attack['target']) is None)):
                self.attack=None;self.stage='main';continue
            if self.stage=='attack_triggers':self.stage='react';return
            if self.stage=='attack_end':self.attack=None;self.stage='main';return
            if self.stage=='start_effects':self.finish_start();continue
            if self.stage=='ending':self.finish_turn();continue
            return
        raise RuleError('Automatic resolution budget exceeded')
    def fight(self):
        a=self.unit(self.attack['attacker']);b=self.unit(self.attack['target'])
        if a is None or b is None:self.stage='attack_end';return
        ap,bp=self.power(a,b),self.power(b,a)
        aw=ap>bp;bw=bp>ap
        if a['id']=='johnny-silverhand-never-stop-fighting' and 'CORPO' in {t.upper() for t in b['classifications']}:aw=True;bw=False
        elif b['id']=='johnny-silverhand-never-stop-fighting' and 'CORPO' in {t.upper() for t in a['classifications']}:bw=True;aw=False
        losers=[(self.active,a,b,bp)] if bw else ([(1-self.active,b,a,ap)] if aw else [(self.active,a,b,bp),(1-self.active,b,a,ap)])
        for p,c,win in ((self.active,a,aw),(1-self.active,b,bw)):
            if win:
                if c['id']=='johnny-silverhand-never-stop-fighting' and ('johnny',c['uid']) not in self.once:
                    self.once.add(('johnny',c['uid']));self.enqueue(p,'ready',source=c,target=c['uid'])
                for g in c['gear']:
                    if g['id']=='satori-sword-of-saburo':self.enqueue(p,'draw',source=c,n=1)
        self.ext_fight(a,b,aw,bw,ap,bp)
        reboot={}
        for p in (0,1):
            effects=[m for m in self.mods if m['kind']=='reboot' and m['uid']==str(p)]
            reboot[p]=bool(effects)
            self.mods=[m for m in self.mods if m not in effects]
        for p,loser,opponent,opower in losers:
            safety=[m for m in self.mods if m['kind']=='safety' and m['uid']==loser['uid']]
            for _ in safety:
                if opower>0:self.enqueue(p,'defeat_fixed',source=loser,target=opponent['uid'])
            self.mods=[m for m in self.mods if m not in safety]
            if opower>0 and not reboot[1-p]:self.defeat(loser,p,fight=True)
        self.stage='attack_end'
    def start_turn(self):
        self.turn+=1;self.sold=False;self.called=[False,False];self.once=set();self.programs=[0,0];self.pending.active=self.active
        if self.turn>self.max_turns:self.reason='turn_limit';return
        if len(self.players[self.active]['gigs'])>=7:self.winner=self.active;self.reason='seven_gigs';return
        self.mods=[m for m in self.mods if m['until']!=self.active]
        self.empty_starts=self.empty_starts+1 if all(not p['fixer'] for p in self.players) else 0
        for c in self.faceups(self.active):
            if c['id']=='hanako-arasaka-daughter-of-the-emperor':self.enqueue(self.active,'hanako_start',source=c)
        self.stage='start_effects'
    def finish_start(self):
        p=self.players[self.active]
        for z in ('field','legends','eddies'):
            for i,c in enumerate(p[z]):
                if self.turn==1 and z=='legends' and i<2:continue
                if not self.blocked_flag(c,'no_ready'):c['ready']=True
        self.draw(self.active);self.stage='roll' if p['fixer'] else 'main'
    def finish_turn(self):
        self.mods=[m for m in self.mods if m['until'] is not None]
        for p in self.players:
            for c in p['field']:c['lag']=False
        if self.empty_starts>=2:self.overtime=True
        self.check_win()
        if not self.finished:self.active=1-self.active;self.start_turn()
    def check_win(self):
        if not self.overtime or self.finished:return
        winners=[i for i,p in enumerate(self.players) if len(p['gigs'])>=7]
        if winners:self.winner=winners[0] if len(winners)==1 else None;self.reason='overtime' if len(winners)==1 else 'tie'
    def observe(self,p):
        def public(c):return deepcopy(c)
        return {'engine':ENGINE_VERSION,'rules':RULES_VERSION,'turn':self.turn,'stage':self.stage,'active':self.active,'you':p,'attack':deepcopy(self.attack),'overtime':self.overtime,'players':[
            {'name':self.names[i],'hand':[public(c) for c in x['hand']] if i==p else {'count':len(x['hand'])},'deck_count':len(x['deck']),
             'field':[dict(public(c),effective_power=self.power(c)) for c in x['field']],
             'legends':[public(c) if c['face_up'] else (dict(public(c),known=True) if i==p and c['uid'] in self.known[p] else {'uid':c['uid'],'face_up':False,'ready':c['ready']}) for c in x['legends']],
             'eddies':[{'uid':c['uid'],'ready':c['ready']} for c in x['eddies']],
             'trash':[public(c) for c in x['trash']],'removed':[public(c) for c in x['removed']],
             'gigs':deepcopy(x['gigs']),'fixer':x['fixer'][:],'street_cred':self.cred(i) if x['gigs'] else None} for i,x in enumerate(self.players)],
             'modifiers':deepcopy(self.mods),'called':self.called[:],'sold_this_turn':self.sold,'programs_played':self.programs[:],
             'revealed_sales':deepcopy(self.notices),'effect':deepcopy(self.flow[0]) if self.flow else None,'pending':deepcopy(self.pending.pending)}
    def check(self):
        ids=[];gids=[]
        for p in self.players:
            for z in ('deck','hand','legends','field','trash','eddies','removed','resolving'):
                for c in p[z]:
                    ids.append(c['uid']);ids += [g['uid'] for g in c['gear']]
                    if c['gear'] and z not in ('field','legends'):raise RuleError('Gear outside play')
            for g in p['gigs']:
                if not 1<=g['value']<=g['sides']:raise RuleError('Gig outside die range')
                gids.append(g['uid'])
        if len(ids)!=len(set(ids)) or set(ids)!=self.card_ids:raise RuleError('Card conservation violated')
        if len(gids)!=len(set(gids)) or sum(len(p['gigs'])+len(p['fixer']) for p in self.players)!=12:raise RuleError('Gig conservation violated')
    def digest(self):
        state={'players':self.players,'turn':self.turn,'stage':self.stage,'active':self.active,'attack':self.attack,'mods':self.mods,'flow':self.flow,'pending':self.pending.__dict__,'first':self.first,'setup_actor':self.setup_actor,'mulligans':self.mulligans,'overtime':self.overtime,'empty_starts':self.empty_starts,'programs':self.programs,'notices':self.notices,'revision':self.revision,'payment':self.payment,'called':self.called,'sold':self.sold,'once':sorted(self.once,key=repr),'known':[sorted(k) for k in self.known],'random':repr(self.rng.getstate()),'result':self.result()}
        return hashlib.sha256(json.dumps(state,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

"""Main-phase resource and card-play primitives.

Effectful cards require registered handlers; never infer executable effects from text.
This component is not a complete match backend.
"""
from copy import deepcopy
from itertools import combinations
from rules_runtime import UnsupportedRulesError

class MainPhase:
    def __init__(self, players, active, handlers=None):
        self.players=deepcopy(players);self.active=active;self.handlers=handlers or {}
        self.sold=False;self.ended=False;self.events=[]

    def resources(self):
        p=self.players[self.active]
        return [c for c in p['eddies']+p['legends'] if c['ready'] and (c in p['eddies'] or not c['face_up'] or c['sellable'])]

    def payments(self,cost):
        if type(cost) is not int or cost<0:return []
        return [[c['instance_id'] for c in group] for group in combinations(self.resources(),cost)]

    def supported(self,c):
        # Explicit vanilla whitelist, verified from the bundled catalog.
        return c['id'] in ('rockn-rockerboy','mantis-blades') or c['id'] in self.handlers

    def legal_actions(self):
        if self.ended:return []
        p=self.players[self.active]; actions=[{'action':'end_turn'}]
        for c in p['hand']:
            if not self.sold and c['sellable']:actions.append({'action':'sell','card':c['instance_id']})
            if not self.supported(c):continue
            targets=[None] if c['type']!='Gear' else [x['instance_id'] for x in p['field']+p['legends'] if x['face_up']]
            for payment in self.payments(c['cost']):
                for target in targets:
                    actions.append({'action':'play','card':c['instance_id'],'payment':payment,'target':target})
        return actions

    def apply(self,action):
        if action not in self.legal_actions():raise ValueError('Illegal action; state unchanged')
        candidate=deepcopy(self)
        candidate._resolve(action)
        candidate.check_invariants()
        self.__dict__.update(candidate.__dict__)

    def _resolve(self,action):
        p=self.players[self.active]
        if action['action']=='end_turn':self.ended=True
        else:
            card=next(c for c in p['hand'] if c['instance_id']==action['card'])
            if action['action']=='sell':
                p['hand'].remove(card);card.update(face_up=False,ready=True);p['eddies'].append(card);self.sold=True
            else:
                # Spending resources can trigger effects. Reject those until a dispatcher exists.
                for c in self.resources():
                    if c['instance_id'] in action['payment']:
                        if c.get('attachments'):raise UnsupportedRulesError('Payment-trigger dispatch not implemented')
                        c['ready']=False
                p['hand'].remove(card);card.update(ready=True,face_up=True)
                if card['type']=='Unit':card['lag']=True;p['field'].append(card)
                elif card['type']=='Gear':
                    host=next(x for x in p['field']+p['legends'] if x['instance_id']==action['target'])
                    host.setdefault('attachments',[]).append(card)
                elif card['type']=='Program':pass
                else:raise ValueError('Cannot play this card type from hand')
                if card['id'] in self.handlers:self.handlers[card['id']](self,card,action)
                if card['type']=='Program':p['trash'].append(card)
        self.events.append(deepcopy(action))

    def check_invariants(self):
        seen=set()
        def visit(c):
            if c['instance_id'] in seen:raise AssertionError('Duplicate card instance')
            seen.add(c['instance_id'])
            for gear in c.get('attachments',[]):visit(gear)
        for p in self.players:
            for zone in ('deck','hand','field','legends','eddies','trash'):
                for c in p[zone]:visit(c)

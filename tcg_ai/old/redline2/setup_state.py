"""Executable pregame state machine (rules 7.5–7.9), with hidden observations."""
from copy import deepcopy
from random import Random
from card_catalog import CardCatalog
from deck_validator import DeckValidator

class SetupState:
    def __init__(self, decks, seed=None):
        if len(decks)!=2: raise ValueError('Two decks required')
        self.rng=Random(seed); self.catalog=CardCatalog(); self.players=[]
        for owner,deck in enumerate(decks):
            valid,errors,_=DeckValidator(self.catalog).validate(deck)
            if not valid: raise ValueError('; '.join(errors))
            player={k:[] for k in ('deck','legends','hand','field','trash','eddies','gigs')}
            player['fixer']=[4,6,8,10,12,20]
            for section in ('legends','units','gears','programs'):
                for entry in deck.get(section,[]):
                    for _ in range(entry.get('count',1)):
                        c=deepcopy(self.catalog.lookup(entry['name']))
                        c.update(instance_id=f'{owner}-{sum(len(player[k]) for k in ("deck","legends"))}',owner=owner,ready=True,face_up=section!='legends')
                        player['legends' if section=='legends' else 'deck'].append(c)
            self.rng.shuffle(player['deck']);self.rng.shuffle(player['legends'])
            self.players.append(player)
        self.actor=self.rng.randrange(2);self.phase='choose_first';self.first=None;self.mulligans=[]

    @property
    def finished(self): return self.phase=='setup_complete'
    def decision_player(self): return self.actor
    def legal_actions(self,player):
        if player!=self.actor or self.finished:return []
        return ([{'action':'go_first'},{'action':'go_second'}] if self.phase=='choose_first' else [{'action':'keep'},{'action':'mulligan'}])
    def validate(self,player,action):
        if action not in self.legal_actions(player):raise ValueError('Illegal setup action')
    def apply(self,player,action):
        self.validate(player,action)
        if self.phase=='choose_first':
            self.first=player if action['action']=='go_first' else 1-player
            for c in self.players[self.first]['legends'][:2]:c['ready']=False
            for p in self.players:
                p['hand']=[p['deck'].pop() for _ in range(6)]
            self.actor=self.first;self.phase='mulligan';return
        if action['action']=='mulligan':
            p=self.players[player];p['deck']+=p['hand'];self.rng.shuffle(p['deck']);p['hand']=[p['deck'].pop() for _ in range(6)]
        self.mulligans.append(player)
        if len(self.mulligans)==2:self.phase='setup_complete';self.actor=self.first
        else:self.actor=1-player
    def observe(self,player):
        # Neither player knows the randomized positions of face-down Legends.
        return {'phase':self.phase,'first_player':self.first,'players':[
            {'hand':deepcopy(p['hand']) if i==player else {'count':len(p['hand'])},
             'deck_count':len(p['deck']),'legends':[{'ready':c['ready'],'face_up':False} for c in p['legends']],
             'fixer':p['fixer'][:]} for i,p in enumerate(self.players)]}
    def check_invariants(self):
        ids=[]
        for p in self.players:
            for zone in ('deck','legends','hand','field','trash','eddies'):ids += [c['instance_id'] for c in p[zone]]
            if len(p['legends'])!=3:raise AssertionError('Legend count changed during setup')
        if len(ids)!=len(set(ids)):raise AssertionError('Duplicate card instance')
    def result(self):
        return {'status':'setup_complete','first_player':self.first,'note':'Setup only; no game winner.'}

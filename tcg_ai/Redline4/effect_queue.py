"""Serializable pending effects with controller-selected order (rules section 10)."""
from copy import deepcopy

class EffectQueue:
    def __init__(self, active):
        self.active=active;self.controller=None;self.pending=[];self.serial=0
    def add(self,controller,kind,source=None,**data):
        if controller not in (0,1):raise ValueError('Invalid controller')
        self.serial+=1
        self.pending.append(dict(id=self.serial,controller=controller,kind=kind,source=deepcopy(source),data=deepcopy(data)))
    def player(self):
        owners={e['controller'] for e in self.pending}
        if not owners:self.controller=None;return None
        if self.controller not in owners:self.controller=self.active if self.active in owners else 1-self.active
        return self.controller
    def choices(self):
        p=self.player();return [deepcopy(e) for e in self.pending if e['controller']==p]
    def take(self,player,effect_id):
        if player!=self.player():raise ValueError('Wrong effect controller')
        e=next((e for e in self.pending if e['id']==effect_id and e['controller']==player),None)
        if e is None:raise ValueError('Unknown pending effect')
        self.pending.remove(e)
        # Keep controller while the effect resolves and potentially creates new effects.
        return e

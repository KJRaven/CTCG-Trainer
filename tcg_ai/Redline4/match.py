"""Validated complete matches with deterministic, replayable action transcripts."""
from copy import deepcopy
from datetime import datetime,timezone
import time,hashlib
from pathlib import Path
def catalog_hash():return hashlib.sha256(Path(__file__).with_name('cyberpunk_tcg_cards.json').read_bytes()).hexdigest()
from uuid import uuid4
from engine import Game
from decks import require
from agents import AgentError
from coverage import ENGINE_VERSION,RULES_VERSION

def run_match(decks,agents,seed=1,max_actions=4000,max_turns=150,on_event=None,stop=None):
    for d in decks:require(d)
    g=Game(decks,seed,max_turns);started=time.monotonic()
    result={'id':uuid4().hex,'decks':deepcopy(decks),'models':[a.model for a in agents],'seed':seed,'max_turns':max_turns,'catalog_sha256':catalog_hash(),'engine':ENGINE_VERSION,'rules':RULES_VERSION,'events':[],'status':'running','started_at':datetime.now(timezone.utc).isoformat()}
    def emit(kind,**data):
        if on_event:on_event({'type':kind,**data})
    emit('match_started',match=result)
    try:
        for seq in range(max_actions):
            if stop and stop():result.update(status='cancelled',winner=None,reason='cancelled');break
            actions=g.legal_actions()
            if g.finished:result.update(g.result());break
            if not actions:raise AgentError('Engine has no legal decision')
            p=g.actor();observation=g.observe(p);before=g.digest();tick=time.monotonic()
            emit('thinking',player=p,turn=g.turn,stage=g.stage,model=agents[p].model)
            index=agents[p].choose(observation,actions)
            if type(index) is not int or not 0<=index<len(actions):raise AgentError('Agent returned an out-of-range choice')
            action=actions[index];turn=g.turn;g.apply(action)
            event={'sequence':seq+1,'turn':turn,'player':p,'action':deepcopy(action),'before':before,'after':g.digest(),'seconds':round(time.monotonic()-tick,4)}
            result['events'].append(event);emit('action',event=event)
        else:result.update(status='incomplete',winner=None,reason='action_limit')
        if g.finished:result.update(g.result())
    except Exception as exc:result.update(status='error',winner=None,reason=type(exc).__name__+': '+str(exc))
    result['seconds']=round(time.monotonic()-started,3);result['action_count']=len(result['events']);emit('match_finished',match=result)
    return result

def replay(record):
    if record.get('engine')!=ENGINE_VERSION or record.get('rules')!=RULES_VERSION or record.get('catalog_sha256')!=catalog_hash():raise ValueError('Replay engine, rules or catalog snapshot differs')
    g=Game(record['decks'],record['seed'],record.get('max_turns',150))
    for event in record['events']:
        g.legal_actions()
        if g.digest()!=event['before']:raise ValueError('Replay diverged before '+str(event['sequence']))
        g.apply(event['action'])
        if g.digest()!=event['after']:raise ValueError('Replay diverged after '+str(event['sequence']))
    return g.result()

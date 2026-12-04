"""Shared scenario helpers for the per-card tests (test_cards_*.py).

Every test builds a tiny, fully controlled position instead of playing a real game:

* ``new()`` returns ``(game, active, rival)`` in the main phase with empty hands, no legends,
  no gigs and no cards in play, so a test only sees what it puts there.
* ``drive`` answers the engine's questions (targets, modes, triggers, payments) from a list of
  *picks*; anything it is not told about is declined (``skip``) or defaults to the first option.
  Unused picks fail the test, so a test cannot silently pass when the effect never asked.

NOTE: ``Game.apply`` deep-copies the game, so card dicts held across an ``apply`` go stale.
Always re-fetch by uid (``card(g, uid)`` / ``g.unit(uid)``) after driving the game.
"""
import sys
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from card_catalog import CardCatalog
from test_rules import started, gig  # noqa: F401  (re-exported)
from copy import deepcopy

CAT = CardCatalog().by_id


class Rigged(Random):
    """Random whose next ``randint`` results can be queued."""
    def __init__(self, *a):
        super().__init__(*a); self.queue = []
    def getstate(self):                      # deepcopy() (used by Game.apply) goes through get/setstate
        return (super().getstate(), list(self.queue))
    def setstate(self, state):
        inner, self.queue = state; super().setstate(inner)
    def randint(self, a, b):
        return self.queue.pop(0) if self.queue else super().randint(a, b)


def put(g, p, slug, zone='field', **kw):
    """Turn a card from the *bottom* of p's deck into ``slug`` in ``zone`` (the top stays free for ``top``)."""
    c = g.players[p]['deck'].pop(0); uid = c['uid']; c.clear(); d = CAT[slug]
    c.update({k: deepcopy(d[k]) for k in ('id', 'name', 'type', 'color', 'cost', 'power', 'ram', 'sellable', 'rules_text',
                                          'classifications', 'ability_markers', 'go_solo')})
    c.update(uid=uid, owner=p, ready=True, face_up=True, lag=False, gear=[]); c.update(kw)
    g.players[p][zone].append(c)
    return c


def new():
    """Main phase, active player ``p`` vs ``q``; empty hands/legends/gigs/board."""
    g = started(); p = g.active; q = 1 - p
    for s in (p, q):
        P = g.players[s]
        P['deck'][0:0] = P['hand']; P['hand'] = []
        P['removed'] += P['legends']; P['legends'] = []
        for d in list(P['gigs']):
            P['fixer'].append(d['sides'])
        P['gigs'] = []
    g.rng = Rigged(7)
    g.check()
    return g, p, q


def gigs(g, p, *specs):
    """Replace player ``p``'s gigs with ``(sides, value)`` pairs."""
    P = g.players[p]
    for d in list(P['gigs']):
        P['fixer'].append(d['sides'])
    P['gigs'] = []
    for sides, value in specs:
        gig(g, p, sides, value)
    return [x['uid'] for x in P['gigs']]


def gid(g, p, sides):
    """uid of player p's gig made from the given die."""
    return f'g{p}:{sides}'


def val(g, uid):
    return g.gig(uid)[1]['value']


def hand(g, p, slug, **kw):
    return put(g, p, slug, 'hand', **kw)


def field(g, p, slug, **kw):
    return put(g, p, slug, 'field', **kw)


def legend(g, p, slug, up=True, **kw):
    return put(g, p, slug, 'legends', face_up=up, **kw)


def eddies(g, p, n, ready=True):
    return [put(g, p, 'rockn-rockerboy', 'eddies', face_up=False, ready=ready) for _ in range(n)]


def ready_eddies(g, p):
    return sum(c['ready'] for c in g.players[p]['eddies'])


def top(g, p, *slugs):
    """Stack the deck so ``slugs[0]`` is the top card, then ``slugs[1]``, ... (returns their uids)."""
    deck = g.players[p]['deck']; ids = []
    for i, slug in enumerate(slugs):
        c = deck[-1 - i]; uid = c['uid']; d = CAT[slug]; c.clear()
        c.update({k: deepcopy(d[k]) for k in ('id', 'name', 'type', 'color', 'cost', 'power', 'ram', 'sellable', 'rules_text',
                                              'classifications', 'ability_markers', 'go_solo')})
        c.update(uid=uid, owner=p, ready=True, face_up=True, lag=False, gear=[]); ids.append(uid)
    return ids


def equip(g, host, slug):
    """Attach a Gear card (taken from the host owner's deck) to ``host``."""
    p = host['owner']
    c = put(g, p, slug, 'hand')
    g.players[p]['hand'].remove(c)
    host['gear'].append(c)
    return c


def card(g, uid):
    return g.card(uid)[0]


def zone(g, c):
    return g.card(c['uid'])[2]


def hand_n(g, p):
    return len(g.players[p]['hand'])


def trash_ids(g, p):
    return [c['id'] for c in g.players[p]['trash']]


def _match(choice, want):
    if want == 'skip':
        return bool(choice.get('skip'))
    if callable(want):
        return bool(want(choice))
    return all(choice.get(k) == v for k, v in want.items())


def drive(g, *picks, limit=120):
    """Resolve everything the engine is asking for.  See module docstring."""
    left = list(picks)
    for _ in range(limit):
        g.advance()
        if g.finished or not (g.flow or g.pending.pending or g.payment):
            assert not left, f'picks never used: {left}'
            return
        acts = g.legal_actions()
        a = None
        if acts and acts[0]['action'] == 'effect':
            for i, want in enumerate(left):
                m = [x for x in acts if _match(x['choice'], want)]
                if m:
                    a = m[0]; del left[i]; break
            if a is None:
                a = next((x for x in acts if x['choice'].get('skip')), acts[0])
        else:
            a = acts[0]
        g.apply(a)
    raise AssertionError('effects did not settle; flow=%r pending=%r' % (g.flow, g.pending.pending))


def options(g):
    """The choices the engine currently offers for the effect being resolved."""
    g.advance()
    for _ in range(20):                       # open triggers / pay costs until a real decision shows up
        acts = g.legal_actions()
        if acts and acts[0]['action'] in ('resolve', 'pay'):
            g.apply(acts[0])
        else:
            break
    return [a['choice'] for a in g.legal_actions() if a['action'] == 'effect']


def targets(g):
    return {c['target'] for c in options(g) if 'target' in c}


def cast(g, p, slug, *picks, host=None):
    """Play a card for free (cost is tested separately) and resolve its effects."""
    c = hand(g, p, slug)
    g.execute_paid(p, {'action': 'play', 'card': c['uid'], 'target': host['uid'] if host else None})
    drive(g, *picks)
    return c['uid']


def cast_open(g, p, slug, host=None):
    """Play a card for free and stop at the first decision."""
    c = hand(g, p, slug)
    g.execute_paid(p, {'action': 'play', 'card': c['uid'], 'target': host['uid'] if host else None})
    g.advance()
    return c['uid']


def call(g, p, slug_or_card, *picks):
    c = slug_or_card if isinstance(slug_or_card, dict) else legend(g, p, slug_or_card, up=False)
    g.execute_paid(p, {'action': 'call', 'card': c['uid']})
    drive(g, *picks)
    return c['uid']


def solo(g, p, slug, *picks):
    c = legend(g, p, slug)
    g.execute_paid(p, {'action': 'go_solo', 'card': c['uid']})
    drive(g, *picks)
    return c['uid']


def ability(g, key, uid, *picks, **match):
    """Take the legal ``ability`` action with this key (and source uid) and resolve it."""
    acts = [a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == key and a['card'] == uid
            and all(a.get(k) == v for k, v in match.items())]
    assert acts, f'ability {key} not legal; legal={[a for a in g.legal_actions() if a["action"] == "ability"]}'
    g.apply(acts[0])
    drive(g, *picks)
    return acts[0]


def attack(g, uid, target, *picks, steal=None, post=()):
    """Declare an attack, pass reactions, resolve the steal/fight and every trigger.

    ``picks`` answer the attack triggers; ``steal`` is a list of gig uids (default: first legal
    option); ``post`` answers effects that appear after the fight/steal.
    """
    g.apply({'action': 'attack', 'card': uid, 'target': target})
    drive(g, *picks)
    assert g.stage == 'react', g.stage
    g.apply({'action': 'end_reactions'})
    if g.stage == 'steal':
        acts = g.legal_actions()
        a = acts[0] if steal is None else next(x for x in acts if sorted(x['gigs']) == sorted(steal))
        g.apply(a)
    drive(g, *post)
    return g


def pass_turn(g):
    """End the active player's turn and start the next one (rolling a gig if required)."""
    g.apply({'action': 'end_turn'})
    drive(g)
    if g.stage == 'roll':
        g.apply(g.legal_actions()[0])
    drive(g)
    assert g.stage == 'main', g.stage


def steal_scene(g, attacker, owner):
    """Put the game in the steal step with ``attacker`` (a Unit of ``owner``) attacking gigs."""
    g.active = owner
    g.attack = {'attacker': attacker['uid'], 'target': 'gigs'}
    g.stage = 'steal'
    g.pending.active = owner


def steal_options(g):
    return [a['gigs'] for a in g.legal_actions() if a['action'] == 'steal']


def stolen_uids(g, p):
    return {x['uid'] for x in g.players[p]['gigs']}


def play_action(g, p, c):
    """The legal 'play' actions for a hand card."""
    return [a for a in g.legal_actions() if a['action'] == 'play' and a['card'] == c['uid']]

"""Effect handlers for the cards added after the first 55 (see CARD_SUPPORT.md).

This is a mixin for ``engine.Game``.  Card text stays data; every effect is an explicit handler
keyed by catalog slug.  Naming convention for task operations (``task['op']``):

* ``x_<op>(t)``      resolves automatically (no player decision),
* ``c_<op>(t)``      returns the legal choices for a decision,
* ``r_<op>(t, x)``   applies the chosen option ``x``,
* ``t_<name>(t, v)`` is a continuation reached from ``pick``/``mode`` style tasks.

A decision with no legal choice is skipped ("fizzles") and its continuation receives ``None``.
Effects that look at cards move them to the owner's ``resolving`` zone so card conservation holds.
"""
from itertools import combinations

ON_PLAY = {
    'adam-smasher-metal-over-meat': 'smasher_wipe', 'caliber-totentanz-s-top-dog': 'caliber_play',
    'chrome-fang': 'chrome_fang', 'gilded-mato-n': 'maton', 'hacked-corpo': 'hacked_corpo',
    'hanako-arasaka-in-a-gilded-cage': 'hanako_cage', 'heywood-ripperdoc': 'heywood',
    'japantown-jonin': 'jonin', 'lizzy-wizzy-delicate-weapon': 'lizzy',
    'maman-brigitte-spirit-of-death': 'brigitte', 'mox-inciters': 'mox_play', 'offduty-malfini': 'malfini',
    'pacifica-netrunner': 'pacifica', 'placide-voodoo-sentinel': 'placide',
    'royce-don-t-call-me-simon': 'royce_play', 'tyger-s-whisper': 'free_call',
    'viktor-vektor-you-might-feel-a-little-pinch': 'viktor_pinch', 'westbrook-netrunner': 'westbrook',
    'yorinobu-arasaka-steel-dragon': 'dragon_play',
}
ON_ATTACK = {
    'el-sombrero-n-la-venganza-lenta': 'sombrero_attack', 'evelyn-parker-scheming-siren': 'evelyn_attack',
    'jackie-welles-ride-or-die-choom': 'jackie_attack', 'panam-palmer-strength-through-family': 'panam_attack',
    'pepe-najarro-working-doubles': 'pepe_attack', 'placide-voodoo-sentinel': 'placide',
    'sketchy-ripper': 'sketchy', 'sasha-yakovleva-won-t-let-you-down': 'sasha_attack',
}
GEAR_ATTACK = {'dying-night-v-s-pistol': 'dyingnight_attack', 'kiroshi-optics': 'kiroshi'}
ON_END = {
    'delamain-cab': 'cab_end', 'misty-olszewski-mender-of-broken-spirits': 'misty_end',
    'modded-kusanagi': 'kusanagi_end', 'modded-muramasa': 'muramasa_end', 'saul-bright-stormrider': 'saul_end',
    'v-roamer-of-the-badlands': 'roamer_end', 'panam-palmer-nomad-cavalry': 'panam_end',
}
ON_CALL = {
    'dexter-deshawn-off-the-grid': 'call_modal', 'padre-man-of-the-cross': 'call_modal',
    'wakako-okada-peace-and-harmony': 'call_modal', 'dum-dum-maelstrom-triggerman': 'dumdum_call',
    'viktor-vektor-sit-down-and-relax': 'viktor_search', 'v-streetkid': 'streetkid_call',
}
ON_DEFEATED = {
    'caliber-totentanz-s-top-dog': 'caliber_def', 'jackie-welles-ride-or-die-choom': 'jackie_def',
    'screw-lovelorn-fool': 'screw_def', 't-bug-amateur-philosopher': 'tbug_def',
    'sasha-yakovleva-won-t-let-you-down': 'sasha_def',
}
BLOCKERS = {
    'augmented-negotiators', 'la-llorona-ghost-of-the-past', 'lizzy-wizzy-delicate-weapon',
    'meredith-stout-stone-cold-corpo', 'mox-inciters', 'rita-wheeler-no-stupid-questions',
}
ON_BLOCK = {'augmented-negotiators': 'negotiators_block', 'la-llorona-ghost-of-the-past': 'llorona_block'}
# slug -> [(key, printed cost, Quick)].  Every ability also spends its source (or the Gear's host).
ABILITY = {
    'alt-cunningham-soulkiller-architect': [('discount', 0, False), ('replay', 1, False)],
    'dexter-deshawn-off-the-grid': [('increase', 0, False)],
    'dum-dum-maelstrom-triggerman': [('boost', 1, True)],
    'evelyn-parker-beautiful-enigma': [('must_attack', 1, False)],
    'goro-takemura-vengeful-bodyguard': [('blocker_grant', 1, True)],
    'johnny-silverhand-rocking-renegade': [('renegade', 2, False)],
    'judy-a-lvarez-braindance-maestro': [('mill', 0, False)],
    'padre-man-of-the-cross': [('setgig', 0, False)],
    'panam-palmer-nomad-cavalry': [('move_gear', 2, False)],
    'river-ward-detective-on-the-hunt': [('free_gear', 0, True)],
    'wakako-okada-peace-and-harmony': [('decrease', 0, False)],
    'judy-a-lvarez-nothing-to-doubt': [('reveal_play', 1, False)],
    'kerry-eurodyne-the-last-rockerboy': [('rock_draw', 0, False)],
    'rogue-amendiares-queen-of-the-afterlife': [('queen_power', 2, True)],
}
GEAR_ABILITY = {'overwatch-panam-s-gift': [('overwatch', 1, True)]}
CALL_MODES = {  # kind -> list of (mode, available(game,p))
    'dexter-deshawn-off-the-grid': ('power', lambda g, p: True),  # FAQ: may choose it with no Unit to affect
    'padre-man-of-the-cross': ('spend', lambda g, p: True),
    'wakako-okada-peace-and-harmony': ('power', lambda g, p: True),
}


class CardsExt:
    # ------------------------------------------------------------------ queries
    def classes(self, c): return {x.upper() for x in c['classifications']}
    def sc(self, p): return self.cred(p)  # Null (-1) is below every real Street Cred
    def more_cred(self, p): return self.sc(p) > self.sc(1 - p)
    def less_cred(self, p): return self.sc(p) < self.sc(1 - p)
    def gig_values(self, p): return [g['value'] for g in self.players[p]['gigs']]
    def high_gigs(self, p): return sum(v >= 8 for v in self.gig_values(p))
    def max_gigs(self, p): return [g for g in self.players[p]['gigs'] if g['value'] == g['sides']]
    def cards_of(self, p, slug): return [c for c in self.faceups(p) if c['id'] == slug]
    def legends_up(self, p): return sum(c['type'] == 'Legend' for c in self.faceups(p))
    def push(self, *tasks): self.flow[0:0] = list(tasks)
    def hosts(self, p): return list(self.faceups(p))

    def ready_eddies(self, p, n):
        for c in self.players[p]['eddies']:
            if n <= 0: break
            if not c['ready']: c['ready'] = True; n -= 1

    def take(self, c):
        for z in ('hand', 'trash', 'resolving', 'deck'):
            zone = self.players[c['owner']][z]
            for i, x in enumerate(zone):
                if x['uid'] == c['uid']: del zone[i]; return z
        return None

    def to_hand(self, c):
        _, p, z, host = self.card(c['uid'])
        if z != 'field' or host is not None: return
        self.players[p]['field'].remove(c)
        self.mods = [m for m in self.mods if m['uid'] != c['uid']]
        for g in c['gear']: self.players[g['owner']]['trash'].append(g)
        c['gear'] = []; c.update(ready=True, face_up=True, lag=False)
        self.players[c['owner']]['hand'].append(c)

    def look(self, p, n):
        ids = []
        for _ in range(n):
            if not self.players[p]['deck']: break
            c = self.players[p]['deck'].pop(); self.players[p]['resolving'].append(c); ids.append(c['uid'])
        return ids

    def know(self, p, c): self.known[p].add(c['uid'])

    # ------------------------------------------------------------------ task builders
    def pick(self, p, zone, then, spec=None, optional=False, **kw):
        return self.task(p, 'pick', zone=zone, spec=spec or {}, optional=optional, then=then, **kw)

    def discard_task(self, p, after=None, **kw):
        return self.pick(p, 'hand', 'discard', after=after, **kw)

    def call_then(self, t, v): getattr(self, 't_' + t['then'])(t, v)

    def fizzle(self, t):
        if 't_' + str(t.get('then')) in dir(self): self.call_then(t, None)

    # ------------------------------------------------------------------ generic decisions
    def zone_cards(self, t):
        p = t['p']; z = t['zone']; owner = t.get('owner', p); P = self.players
        sides = [t['side']] if t.get('side') is not None else [0, 1]
        if z == 'hand': return list(P[owner]['hand'])
        if z == 'trash': return list(P[owner]['trash'])
        if z == 'hand_trash': return list(P[owner]['hand']) + list(P[owner]['trash'])
        if z == 'look': return [c for c in P[owner]['resolving'] if c['uid'] in t['look']]
        if z == 'units': return [c for s in sides for c in P[s]['field']]
        if z == 'gear': return [g for s in sides for h in self.faceups(s) for g in h['gear']]
        if z == 'hosts': return self.hosts(owner)
        if z == 'legends_down': return [c for c in P[owner]['legends'] if not c['face_up']]
        if z == 'legends_up': return [c for c in P[owner]['legends'] if c['face_up']]
        if z == 'host_gear': return list(self.card(t['host'])[0]['gear'])
        if z == 'gigs':
            return [g for g in P[owner]['gigs'] if g['value'] not in t.get('not_values', []) and (not t.get('only_max') or g['value'] == g['sides'])
                    and ('allowed' not in t or g['uid'] in t['allowed'])]
        raise ValueError('Unknown zone ' + z)

    def match(self, c, s):
        for k, v in s.items():
            if k == 'type' and c['type'] != v: return False
            if k == 'max_cost' and (c['cost'] is None or c['cost'] > v): return False
            if k == 'cost_in' and c['cost'] not in v: return False
            if k == 'cls' and v.upper() not in self.classes(c): return False
            if k == 'max_power' and self.power(c) > v: return False
            if k == 'max_power_d20':
                d = max((g['value'] for g in self.players[v]['gigs'] if g['sides'] == 20), default=None)
                if d is None or self.power(c) > d: return False
            if k == 'lt_friendly_max':
                if not self.power(c) < max((self.power(x) for x in self.players[v]['field']), default=-1): return False
            if k == 'ready' and c['ready'] != v: return False
            if k == 'equipped' and bool(c['gear']) != v: return False
            if k == 'not_uid' and c['uid'] == v: return False
            if k == 'uids' and c['uid'] not in v: return False
            if k == 'power_is' and self.power(c) != v: return False
            if k == 'color' and c['color'] != v: return False
        return True

    def c_pick(self, t):
        out = []
        for c in self.zone_cards(t):
            if not self.match(c, t.get('spec', {})): continue
            key = 'gig' if t['zone'] == 'gigs' else 'target'
            out.append({key: c['uid'], 'name': c.get('name', ''), 'cost': c.get('cost')} if key == 'target' else {key: c['uid'], 'value': c['value']})
        if not out: return []
        return ([{'skip': True}] if t.get('optional') else []) + out

    def r_pick(self, t, x):
        if x.get('skip'): v = None
        elif 'gig' in x: v = self.gig(x['gig'])[1]
        else: v = self.card(x['target'])[0]
        self.call_then(t, v)

    def c_mode(self, t): return ([{'skip': True}] if t.get('optional') else []) + [{'mode': m} for m in t['options']]
    def r_mode(self, t, x): self.call_then(t, None if x.get('skip') else x['mode'])

    def c_opay(self, t):
        return [{'skip': True}] + ([{'pay': True}] if len(self.ready_resources(t['p'])) >= t['cost'] else [])

    def r_opay(self, t, x):
        if x.get('skip'): self.call_then(t, False); return
        self.payment = {'p': t['p'], 'remaining': t['cost'], 'action': {'action': 'effect_paid', 'task': t}}

    # ------------------------------------------------------------------ continuations: shared
    def t_discard(self, t, c):
        if c is None: return
        self.take(c); self.players[c['owner']]['trash'].append(c)
        if t.get('after'): getattr(self, 't_' + t['after'])(t, c)

    def t_to_hand(self, t, c):
        if c is not None: self.take(c); self.players[c['owner']]['hand'].append(c)

    def t_to_hand_more(self, t, c):
        if c is None: return
        self.take(c); self.players[c['owner']]['hand'].append(c)
        left = t.get('more', 0) - 1
        if left > 0:
            self.push(self.pick(t['p'], 'look', 'to_hand_more', optional=True, look=t['look'], more=left))

    def t_defeat(self, t, c):
        if c is not None and self.unit(c['uid']) is not None: self.defeat(c, self.card(c['uid'])[1])

    def t_bottom_unit(self, t, c):
        if c is not None: self.bottom(c)

    def t_spend_unit(self, t, c):
        if c is not None and c['ready']: self.spend(c, self.card(c['uid'])[1])

    def t_plus2(self, t, c):
        if c is not None: self.add_mod('power', c['uid'], 2)

    def t_plus1(self, t, c):
        if c is not None: self.add_mod('power', c['uid'], 1)

    def t_minus2(self, t, c):
        if c is not None: self.add_mod('power', c['uid'], -2)

    def t_must_attack(self, t, c):
        if c is not None: self.add_mod('must_attack', c['uid'], until=t['p'])

    def t_lock_ready(self, t, c):
        if c is not None: self.add_mod('no_ready', c['uid'], until=t['p'])

    def x_look_end(self, t):
        p = t['p']; cards = [c for c in self.players[p]['resolving'] if c['uid'] in t['look']]
        for c in cards: self.players[p]['resolving'].remove(c)
        if t.get('mode') == 'top':  # first looked card was the top; put back so it is top again
            self.players[p]['deck'] += list(reversed(cards))
        else:
            self.rng.shuffle(cards); self.players[p]['deck'][0:0] = cards

    def x_trash_find(self, t):
        p = t['p']; ids = []
        for _ in range(t['n']):
            if not self.players[p]['deck']: break
            c = self.players[p]['deck'].pop(); self.players[p]['trash'].append(c); ids.append(c['uid'])
        spec = dict(t.get('spec', {}))
        if t.get('among', True): spec['uids'] = ids
        self.push(self.pick(p, 'trash', t['then'], spec, optional=t.get('optional', False), **t.get('extra', {})))

    # ------------------------------------------------------------------ playing cards for free
    def cast(self, p, c, bottom=False):
        """Run a Program (already in the owner's resolving zone) without paying for it."""
        self.programs[p] += 1
        self.ext_program_played(p, c)
        self.push(*(self.program_tasks(p, c) + [self.task(p, 'finish_program', uid=c['uid'], bottom=bottom)]))

    def free_play(self, p, c, other_only=None, bottom=False, reach=False):
        """Play ``c`` for free.  ``c`` must be in the owner's resolving zone."""
        if c['type'] == 'Unit':
            self.players[p]['resolving'].remove(c); c.update(ready=True, lag=True, face_up=True, gear=[])
            self.players[p]['field'].append(c)
            if reach: self.add_mod('adrenaline_units', c['uid'])
            self.on_play(p, c)
        elif c['type'] == 'Gear':
            spec = {'not_uid': other_only} if other_only else {}
            zone = 'units' if other_only else 'hosts'
            self.push(self.pick(p, zone, 'equip_free', spec, side=p, owner=p, gear=c['uid']))
        elif c['type'] == 'Program': self.cast(p, c, bottom)

    def t_equip_free(self, t, host):
        g = self.card(t['gear'])[0]
        if host is None or self.card(host['uid'])[2] not in ('field', 'legends'):
            self.take(g); self.players[g['owner']]['trash'].append(g); return
        self.take(g); host['gear'].append(g); self.ext_gear_played(t['p'], g)

    def t_free_unit(self, t, c):
        if c is None: return
        self.take(c); self.players[t['p']]['resolving'].append(c); self.free_play(t['p'], c, reach=t.get('reach', False))

    def t_free_unit_more(self, t, c):
        if c is None: return
        self.t_free_unit(t, c)
        left = t.get('left', 1) - 1
        if left > 0:
            self.push(self.pick(t['p'], 'trash', 'free_unit_more', {'type': 'Unit', 'max_cost': 3}, optional=True, left=left))

    def t_free_any(self, t, c):
        if c is None: return
        self.take(c); self.players[t['p']]['resolving'].append(c)
        self.free_play(t['p'], c, other_only=t.get('other_only'), bottom=t.get('bottom', False), reach=t.get('reach', False))

    # ------------------------------------------------------------------ cost / power / restrictions
    def ext_cost(self, c, p, n):
        slug = c['id']
        if slug == 'zetatech-berserk': n = max(1, n - self.legends_up(p))
        elif slug in ('octant', 'carnage-at-the-colosseum'): n = max(1, n - self.high_gigs(p))
        elif slug == 'trauma-team-operatives': n = max(1, n - sum(x['type'] == 'Unit' for x in self.players[p]['trash']))
        elif slug == 'we-gotta-live-together' and len(self.players[1 - p]['gigs']) >= len(self.players[p]['gigs']) + 2: n = 3
        if c['type'] == 'Gear' and 'CYBERWARE' in self.classes(c) and ('cyberware', p) not in self.once \
                and any(x['id'] == 'viktor-vektor-drop-your-illusions' for x in self.players[p]['field']):
            n = max(1, n - 3)
        if c['type'] == 'Program':
            cut = sum(m['amount'] for m in self.mods if m['kind'] == 'program_discount' and m['uid'] == str(p))
            if cut: n = max(1, n - cut)
        return n

    def ext_power(self, c, opp):
        v = 0; o = c['owner']; slug = c['id']
        if slug == 'royce-psycho-on-the-edge' and self.active == o: v += 2 * len(c['gear'])
        if self.attack and self.attack['attacker'] == c['uid'] and c['type'] == 'Unit':
            if 'ARASAKA' in self.classes(c): v += len(self.cards_of(o, 'saburo-arasaka-stubborn-patriarch'))
            v += 2 * sum(x['id'] == 'saul-bright-stormrider' and x['uid'] != c['uid'] for x in self.players[o]['field'])
        if self.attack and self.attack['attacker'] == c['uid'] and c['type'] == 'Legend':
            pass  # Saburo/Saul buff Units only
        if opp:
            if slug == 'meredith-stout-stone-cold-corpo' and opp is not True and opp['type'] == 'Legend': v += 2
            for m in self.mods:
                if m['kind'] == 'fight_legends' and m['uid'] == c['uid']: v += self.legends_up(o)
        return v

    def steal_pool(self, p, c):
        pool = []
        for g in self.players[1 - p]['gigs']:
            bad = False
            for m in self.mods:
                if m['uid'] != str(1 - p): continue
                if m['kind'] == 'steal_cap_unit' and c['type'] == 'Unit' and g['value'] > self.power(c): bad = True
                if m['kind'] == 'steal_floor_legend' and c['type'] == 'Legend' and g['value'] < self.power(c): bad = True
            if not bad: pool.append(g)
        return pool

    def unblockable(self, c):
        return c['id'] == 'mt0d12-flathead' and self.less_cred(c['owner'])

    def can_hit_ready(self, c, p, t):
        if self.blocked_flag(c, 'attack_ready'): return True
        return c['id'] == 'valentino-guerrera' and self.more_cred(p) and self.blocker(t)

    def forced_units(self, p):
        return {m['uid'] for m in self.mods if m['kind'] == 'must_attack'
                and (self.unit(m['uid']) is not None and self.unit(m['uid'])['owner'] == p)}

    # ------------------------------------------------------------------ event hooks
    def ext_spent(self, c, p):
        for g in c['gear']:
            if g['id'] == 'tetratronic-rippler': self.enqueue(p, 'rippler', source=c)
            if g['id'] == 'arasaka-emergency-radioport': self.enqueue(p, 'radioport', source=c)
        if c['gear'] and c['type'] in ('Unit', 'Legend'):
            for alt in self.cards_of(p, 'alt-cunningham-mother-of-daemons'): self.enqueue(p, 'draw', source=alt, n=1)
        if c['id'] == 'rita-wheeler-no-stupid-questions' and ('rita', c['uid']) not in self.once:
            self.once.add(('rita', c['uid'])); self.enqueue(p, 'rita_loot', source=c)

    def ext_on_play(self, p, c):
        op = ON_PLAY.get(c['id'])
        if op: self.enqueue(p, op, source=c)
        self.ext_blue_play(p, c)

    def ext_blue_play(self, p, c):
        if c['color'] == 'Blue' and c['type'] in ('Unit', 'Gear') and ('jpour', p) not in self.once:
            self.once.add(('jpour', p))  # FAQ: the first Blue Unit/Gear counts even if Jackie is not face-up yet
            for j in self.cards_of(p, 'jackie-welles-pour-one-out-for-me'):
                self.enqueue(p, 'jpour', source=j); break

    def ext_gear_played(self, p, g):
        if 'CYBERWARE' in self.classes(g): self.once.add(('cyberware', p))
        self.ext_blue_play(p, g)

    def ext_program_played(self, p, c):
        if 'BRAINDANCE' in self.classes(c):
            for j in self.cards_of(p, 'judy-a-lvarez-braindance-maestro'): self.enqueue(p, 'judy_bd', source=j)

    def ext_attacked(self, p, c):
        op = ON_ATTACK.get(c['id'])
        if op: self.enqueue(p, op, source=c)
        for g in c['gear']:
            if g['id'] in GEAR_ATTACK: self.enqueue(p, GEAR_ATTACK[g['id']], source=c)
        self.mods = [m for m in self.mods if not (m['kind'] == 'attack_ready' and m['uid'] == c['uid'])]
        if 'ARASAKA' in self.classes(c) and c['type'] == 'Unit' and ('embrace', p) not in self.once:
            self.once.add(('embrace', p))  # FAQ: the first ARASAKA attack counts even if Yorinobu is called later
            for y in self.cards_of(p, 'yorinobu-arasaka-embracing-destruction'):
                self.enqueue(p, 'embrace', source=y); break

    def ext_blocked(self, p, c):
        op = ON_BLOCK.get(c['id'])
        if op: self.enqueue(p, op, source=c)
        for g in self.cards_of(p, 'goro-takemura-vengeful-bodyguard'): self.enqueue(p, 'goro_loot', source=g)

    def ext_called(self, p, c):
        op = ON_CALL.get(c['id'])
        if op: self.enqueue(p, op, source=c)

    def ext_defeated(self, snap, controller):
        op = ON_DEFEATED.get(snap['id'])
        if op: self.enqueue(controller, op, source=snap)
        for g in snap['gear']:
            if g['id'] == 'the-relic-experimental-biochip': self.enqueue(controller, 'relic', source=snap)
        if snap['gear'] and snap['type'] == 'Unit':
            for r in self.cards_of(controller, 'river-ward-detective-on-the-hunt'): self.enqueue(controller, 'river_search', source=r)
        if 'ARASAKA' in self.classes(snap) and snap['type'] == 'Unit' and ('dragon_first',) not in self.once:
            self.once.add(('dragon_first',))  # FAQ: first ARASAKA defeat each turn; a defeated Dragon counts itself
            for q in (0, 1):
                dragons = [d for d in self.players[q]['field'] if d['id'] == 'yorinobu-arasaka-steel-dragon']
                if snap['id'] == 'yorinobu-arasaka-steel-dragon' and snap['owner'] == q: dragons.append(snap)
                for d in dragons: self.enqueue(q, 'draw', source=d, n=1)

    def ext_end_turn(self, p):
        for c in self.faceups(p):
            op = ON_END.get(c['id'])
            if op: self.enqueue(p, op, source=c)
            for g in c['gear']:
                if g['id'] == 'dying-night-v-s-pistol' and c['name'].split(':')[0] == 'V': self.once.add(('dnready', g['uid'], p))
        for key in sorted(k for k in self.once if k[0] == 'dnready' and k[2] == p):
            self.enqueue(p, 'dyingnight_end', source=None)  # FAQ: still readies after V is defeated
        for q in (0, 1):
            for c in self.players[q]['field']:
                if ('cyberdoom', c['uid']) in self.once: self.enqueue(q, 'defeat_fixed', source=c, target=c['uid'])

    def ext_rolled(self, p, g):
        if self.cards_of(p, 'kerry-eurodyne-axe-attitude-audience'):
            self.push(self.task(p, 'kerry_choice', gig=g['uid']))

    def ext_gig_changed(self, actor, owners):
        if actor is None: return
        for q in set(owners):
            if q == actor: continue
            for m in self.players[q]['field']:
                if m['id'] == 'meredith-stout-stone-cold-corpo': self.enqueue(q, 'meredith', source=m)

    def ext_fight(self, a, b, aw, bw, ap, bp):
        """Extra fight bookkeeping.  Called before the losers are defeated; triggers resolve afterwards."""
        for c in (a, b):
            if any(m['kind'] == 'cyber' and m['uid'] == c['uid'] for m in self.mods): self.once.add(('cyberdoom', c['uid']))
        for c, win, lose, margin in ((a, aw, bw, ap - bp), (b, bw, aw, bp - ap)):
            p = c['owner']
            if lose and c['id'] == 'maelstrom-zealots':
                self.enqueue(p, 'defeat_fixed', source=c, target=(b if c is a else a)['uid'])
            if win and margin >= 3:
                for m in list(self.mods):
                    if m['kind'] == 'appetite' and m['uid'] == c['uid']:
                        self.mods.remove(m); self.enqueue(p, 'appetite_steal', source=c); break

    # ------------------------------------------------------------------ stealing
    def steal_tasks(self, p, c, gigs):
        tasks = []
        for uid in gigs:
            for _ in self.cards_of_field(1 - p, 'alt-cunningham-mother-of-daemons'):
                if c['type'] == 'Unit': tasks.append(self.task(1 - p, 'alt_prevent', gig=uid, unit=c['uid']))
        return tasks + [self.task(p, 'complete_steal', unit=c['uid'], gigs=list(gigs))]

    def cards_of_field(self, p, slug): return [c for c in self.players[p]['field'] if c['id'] == slug]

    def x_complete_steal(self, t):
        p = t['p']; c = self.unit(t['unit'])
        moved = [g for g in self.players[1 - p]['gigs'] if g['uid'] in t['gigs']]
        if not moved: return
        self.players[1 - p]['gigs'] = [g for g in self.players[1 - p]['gigs'] if g['uid'] not in t['gigs']]
        self.players[p]['gigs'] += moved
        self.check_win()
        if c is None: return
        self.on_stolen(p, c, moved)

    def on_stolen(self, p, c, moved):
        self.once.add(('stole', c['uid']))
        if any(m['kind'] == 'cyber' and m['uid'] == c['uid'] for m in self.mods): self.once.add(('cyberdoom', c['uid']))
        for g in c['gear']:
            if g['id'] == 'gorilla-arms' and ('gorilla', c['uid']) not in self.once:
                self.once.add(('gorilla', c['uid'])); self.enqueue(p, 'gorilla', source=c)
        queens = [x for x in self.players[p]['field'] if x['id'] == 'rogue-amendiares-queen-of-the-afterlife' and x['uid'] != c['uid']]
        for g in moved:
            if c['id'] == 'maelstrom-goons' and c['gear']: self.enqueue(p, 'goons', source=c)
            for r in self.cards_of_field(p, '6th-street-recruits'):
                if g['sides'] == 6 and c['type'] == 'Unit': self.enqueue(p, 'sixth_street', source=r)
            if c['id'] == 'v-roamer-of-the-badlands': self.enqueue(p, 'roamer_up', source=c, gig=g['uid'])
            if c['id'] == 'wraith-marauders': self.enqueue(p, 'wraith', source=c, value=g['value'])
            if c['type'] == 'Legend':
                for r in self.cards_of(p, 'rogue-amendiares-preem-solo'): self.enqueue(p, 'rogue_gig', source=r, value=g['value'])
            if c['type'] == 'Unit' and g['value'] < self.power(c) and ('queenfirst', p) not in self.once:
                self.once.add(('queenfirst', p))  # FAQ: only the first qualifying steal each turn, whether or not a Queen is out yet
                if queens: self.enqueue(p, 'queen_ready', source=queens[0])
        if c['type'] == 'Unit' and self.classes(c) & {'CORPO', 'GANGER'}:
            for e in self.cards_of(p, 'evelyn-parker-beautiful-enigma'): self.enqueue(p, 'ready_eddie', source=e, n=1)

    def c_alt_prevent(self, t):
        g = self.gig(t['gig'])[1]
        pending = any(x['op'] == 'complete_steal' and t['gig'] in x['gigs'] for x in self.flow)
        if g is None or not pending: return []
        hand = [c for c in self.players[t['p']]['hand'] if c['cost'] == g['value']]
        return ([{'skip': True}] + [{'target': c['uid'], 'name': c['name']} for c in hand]) if hand else []

    def r_alt_prevent(self, t, x):
        if x.get('skip'): return
        c = self.card(x['target'])[0]; self.take(c); self.players[c['owner']]['trash'].append(c)
        for task in self.flow:
            if task['op'] == 'complete_steal' and task['unit'] == t['unit']:
                task['gigs'] = [u for u in task['gigs'] if u != t['gig']]

    def x_gorilla(self, t):
        p = t['p']; c = self.unit(t['source']['uid'])
        if c is None: return
        self.push(self.pick(p, 'gigs', 'gorilla_steal', owner=1 - p, not_values=self.gig_values(p), unit=c['uid'],
                            allowed=[g['uid'] for g in self.steal_pool(p, c)]))

    def t_gorilla_steal(self, t, g):
        c = self.unit(t['unit'])
        if g is not None and c is not None: self.push(*self.steal_tasks(t['p'], c, [g['uid']]))

    def x_appetite_steal(self, t):
        p = t['p']; c = self.unit(t['source']['uid'])
        if c is None: return
        self.push(self.pick(p, 'gigs', 'gorilla_steal', owner=1 - p, unit=c['uid'], allowed=[g['uid'] for g in self.steal_pool(p, c)]))

    def x_goons(self, t): self.push(self.discard_task(1 - t['p']))
    def x_sixth_street(self, t): self.push(self.task(t['p'], 'adjust', low=0, high=6))
    def x_roamer_up(self, t): self.push(self.task(t['p'], 'adjust', low=0, high=5, only=[t['gig']]))

    def x_wraith(self, t):
        p = t['p']
        self.push(self.pick(p, 'units', 'ready_unit', {'power_is': t['value'], 'not_uid': t['source']['uid']}, side=p, optional=False))

    def x_rogue_gig(self, t):
        p = t['p']
        if t['value'] % 2 == 0: self.draw(p)
        else: self.push(self.discard_task(1 - p))

    def x_queen_ready(self, t): self.ready_eddies(t['p'], 2)
    def x_ready_eddie(self, t): self.ready_eddies(t['p'], t.get('n', 1))

    def t_ready_unit(self, t, c):
        if c is not None and not self.blocked_flag(c, 'no_ready'): c['ready'] = True

    # ------------------------------------------------------------------ abilities (Spend / Quick)
    def ability_cost(self, c, key, base):
        if c['id'] == 'johnny-silverhand-rocking-renegade' and key == 'renegade':
            return max(0, base - self.high_gigs(c['owner']))
        return base

    def ability_ok(self, p, src, key):
        P = self.players[p]; R = self.players[1 - p]
        if key in ('increase', 'decrease'): return bool(self.gigs())
        if key == 'boost': return True  # FAQ: may choose a Unit with no Gear
        if key == 'must_attack': return bool(R['field'])
        if key == 'blocker_grant': return any(u['cost'] is not None and u['cost'] <= 4 for u in P['field'])
        if key == 'renegade': return bool(P['field'])
        if key == 'move_gear': return bool(src['gear']) and any(not u['gear'] for u in P['field'])
        if key == 'free_gear': return True  # FAQ: may activate and fail to play a Gear
        if key == 'queen_power': return bool(R['field'])
        if key == 'overwatch': return True  # FAQ: may activate with an empty hand
        if key == 'setgig': return bool(P['gigs']) and bool(R['gigs'])
        if key == 'mill': return bool(P['deck'])
        return True

    def ext_abilities(self, p, react):
        out = []; resources = len(self.ready_resources(p))
        for host in self.faceups(p):
            if not host['ready'] or host in self.players[p]['field'] and host['lag']: continue
            pool = 1 if host in self.players[p]['legends'] and host['sellable'] else 0
            entries = [(host, k) for k in ABILITY.get(host['id'], [])]
            entries += [(g, k) for g in host['gear'] for k in GEAR_ABILITY.get(g['id'], [])]
            for src, (key, base, quick) in entries:
                if react and not quick: continue
                if not self.ability_ok(p, src if src is host else host, key): continue
                if key == 'replay':
                    for pr in self.players[p]['trash']:
                        cost = self.cost(pr, p) if pr['type'] == 'Program' else None
                        if cost is not None and 1 + cost <= resources - pool:
                            out.append({'action': 'ability', 'card': src['uid'], 'key': key, 'program': pr['uid'], 'cost': 1 + cost})
                    continue
                cost = self.ability_cost(host, key, base)
                if cost <= resources - pool:
                    out.append({'action': 'ability', 'card': src['uid'], 'key': key, 'cost': cost})
        return out

    def run_ability(self, p, a):
        src = self.card(a['card'])[0]
        getattr(self, 'ab_' + a['key'])(p, a, src)

    def ab_discount(self, p, a, src): self.add_mod('program_discount', str(p), self.minimum(p))  # fixed on resolution; activations stack
    def ab_increase(self, p, a, src): self.push(self.task(p, 'adjust', low=0, high=2))
    def ab_decrease(self, p, a, src): self.push(self.task(p, 'adjust', low=-2, high=0))
    def ab_setgig(self, p, a, src): self.push(self.task(p, 'set_gig', cross=True))
    def ab_must_attack(self, p, a, src): self.push(self.pick(p, 'units', 'must_attack', side=1 - p))
    def ab_boost(self, p, a, src): self.push(self.pick(p, 'units', 'boost_gear', side=p))
    def ab_blocker_grant(self, p, a, src): self.push(self.pick(p, 'units', 'goro_grant', {'max_cost': 4}, side=p))
    def ab_renegade(self, p, a, src): self.push(self.pick(p, 'units', 'renegade', side=p))
    def ab_queen_power(self, p, a, src):
        self.push(self.pick(p, 'units', 'queen_power', side=1 - p, queen=src['uid']))
    def ab_rock_draw(self, p, a, src):
        if self.high_gigs(p): self.draw(p, 2)

    def ab_replay(self, p, a, src):
        c = self.card(a['program'])[0]; self.take(c); self.players[p]['resolving'].append(c)
        self.mods = [m for m in self.mods if not (m['kind'] == 'program_discount' and m['uid'] == str(p))]
        self.cast(p, c, bottom=True)

    def ab_mill(self, p, a, src):
        if not self.players[p]['deck']: return
        c = self.players[p]['deck'].pop(); self.players[p]['trash'].append(c)
        if c['type'] == 'Program': self.push(self.pick(p, 'trash', 'to_hand', {'uids': [c['uid']]}, optional=True))

    def ab_move_gear(self, p, a, src):
        self.push(self.pick(p, 'host_gear', 'pm_gear', host=src['uid']))

    def t_pm_gear(self, t, g):
        if g is not None: self.push(self.pick(t['p'], 'units', 'pm_move', {'equipped': False}, side=t['p'], gear=g['uid'], host=t['host']))

    def t_pm_move(self, t, u):
        g = self.card(t['gear'])[0]; host = self.card(t['host'])[0]
        if u is None or g is None or g not in host['gear']: return
        host['gear'].remove(g); u['gear'].append(g)
        if not self.blocked_flag(u, 'no_ready'): u['ready'] = True

    def ab_free_gear(self, p, a, src):
        self.push(self.pick(p, 'hand', 'free_any', {'type': 'Gear', 'max_cost': 2}, optional=False))

    def ab_reveal_play(self, p, a, src):
        ids = self.look(p, 1)
        if ids: self.push(self.task(p, 'judy_reveal', look=ids))

    def c_judy_reveal(self, t):
        c = self.card(t['look'][0])[0]; opts = [{'mode': 'hand', 'name': c['name']}]
        if c['type'] != 'Gear' or self.hosts(t['p']): opts.insert(0, {'mode': 'play', 'name': c['name']})
        return opts

    def r_judy_reveal(self, t, x):
        p = t['p']; c = self.card(t['look'][0])[0]
        if x['mode'] == 'hand': self.take(c); self.players[p]['hand'].append(c)
        else: self.free_play(p, c)

    def ab_overwatch(self, p, a, src):
        self.push(self.discard_task(p, after='overwatch_defeat', unit=None))

    def t_overwatch_defeat(self, t, c):
        self.push(self.pick(t['p'], 'units', 'defeat', {'ready': False, 'max_cost': c['cost'] if c['cost'] is not None else -1}, side=1 - t['p']))

    def t_boost_gear(self, t, c):
        if c is not None: self.add_mod('power', c['uid'], len(c['gear']))

    def t_goro_grant(self, t, c):
        if c is None: return
        self.add_mod('blocker', c['uid'])
        if self.pairs(t['p']): self.add_mod('power', c['uid'], 1)

    def t_renegade(self, t, c):
        if c is None: return
        self.add_mod('adrenaline_units', c['uid'])
        if 'ROCKER' in self.classes(c): self.add_mod('power', c['uid'], 2)

    def t_queen_power(self, t, c):
        q = self.unit(t['queen'])
        if c is not None and q is not None: self.add_mod('power', c['uid'], -self.power(q))

    # ------------------------------------------------------------------ Legends: Call effects
    def c_call_modal(self, t):
        slug = t['source']['id']; mode, ok = CALL_MODES[slug]
        return [{'mode': 'draw'}] + ([{'mode': mode}] if ok(self, t['p']) else [])

    def r_call_modal(self, t, x):
        p = t['p']; slug = t['source']['id']
        if x['mode'] == 'draw': self.draw(p); return
        if slug == 'dexter-deshawn-off-the-grid': self.push(self.pick(p, 'units', 'plus2', side=p))
        elif slug == 'padre-man-of-the-cross': self.push(self.pick(p, 'units', 'spend_unit', side=1 - p))
        else: self.push(self.pick(p, 'units', 'minus2', side=1 - p))

    def x_dumdum_call(self, t): self.push(self.pick(t['p'], 'gear', 'dumdum_gear', side=t['p'], optional=True))

    def t_dumdum_gear(self, t, g):
        if g is None: self.draw(t['p']); return
        self.defeat(g, t['p']); self.draw(t['p'], 2)

    def x_viktor_search(self, t):
        p = t['p']; ids = self.look(p, 5)
        self.push(self.pick(p, 'look', 'to_hand_more', {'type': 'Gear', 'max_cost': 2}, optional=True, look=ids, more=2),
                  self.task(p, 'look_end', look=ids))

    def x_streetkid_call(self, t):
        self.push(self.task(t['p'], 'trash_find', n=3, then='to_hand', among=False, spec={'type': 'Program', 'cls': 'Braindance'}))

    # ------------------------------------------------------------------ Gear
    def c_rippler(self, t):
        deck = self.players[t['p']]['deck']
        if not deck: return []
        return [{'mode': 'keep', 'name': deck[-1]['name']}, {'mode': 'trash', 'name': deck[-1]['name']}]

    def r_rippler(self, t, x):
        deck = self.players[t['p']]['deck']
        if x['mode'] == 'trash' and deck: self.players[t['p']]['trash'].append(deck.pop())

    def x_radioport(self, t): self.push(self.pick(t['p'], 'legends_down', 'radioport_look', optional=True))
    def t_radioport_look(self, t, c):
        if c is None: return
        self.know(t['p'], c)
        if 'ARASAKA' in self.classes(c) or 'Go Solo' in c['ability_markers']:
            self.push(self.task(t['p'], 'free_call', only=c['uid']))

    def x_kiroshi(self, t): self.push(self.pick(t['p'], 'legends_down', 'peek'))
    def t_peek(self, t, c):
        if c is not None: self.know(t['p'], c)

    def x_dyingnight_attack(self, t):
        if t['source']['name'].split(':')[0] == 'V':
            for g in t['source']['gear']:
                if g['id'] == 'dying-night-v-s-pistol': self.once.add(('dnready', g['uid'], t['p']))
        self.push(self.task(t['p'], 'adjust', low=-2, high=0))
    def x_dyingnight_end(self, t): self.ready_eddies(t['p'], 2)

    # ------------------------------------------------------------------ Units: Play effects
    def x_smasher_wipe(self, t):
        for c in list(self.players[0]['field'] + self.players[1]['field']):
            if c['uid'] != t['source']['uid']: self.defeat(c, c['owner'])

    def x_caliber_play(self, t): self.push(self.pick(t['p'], 'units', 'defeat', {'max_cost': 2}, side=1 - t['p']))
    def x_chrome_fang(self, t): self.add_mod('steal_cap_unit', str(t['p']), until=t['p'])
    def x_westbrook(self, t): self.add_mod('steal_floor_legend', str(t['p']), until=t['p'])

    def x_maton(self, t): self.push(self.pick(t['p'], 'gear', 'maton_gear', side=t['p'], optional=True))
    def t_maton_gear(self, t, g):
        if g is None: return
        self.defeat(g, t['p']); self.push(self.pick(t['p'], 'units', 'defeat', {'max_cost': 3}, side=1 - t['p']))

    def x_hacked_corpo(self, t): self.push(self.task(t['p'], 'trash_find', n=3, then='to_hand', spec={'type': 'Program'}))

    def x_hanako_cage(self, t):
        p = t['p']; ids = self.look(p, 4)
        self.push(self.pick(p, 'look', 'cage', {'cost_in': self.gig_values(p)}, optional=True, look=ids), self.task(p, 'look_end', look=ids))
    def t_cage(self, t, c):
        if c is None: return
        self.take(c); self.players[c['owner']]['hand'].append(c)
        self.push(self.pick(t['p'], 'look', 'cage', {'cost_in': self.gig_values(t['p'])}, optional=True, look=t['look']))

    def x_heywood(self, t): self.push(self.pick(t['p'], 'gear', 'heywood_gear', optional=True))
    def t_heywood_gear(self, t, g):
        if g is None: return
        cost = g['cost']; self.defeat(g, t['p'])
        if cost in self.gig_values(t['p']): self.draw(t['p'])

    def x_jonin(self, t): self.push(self.pick(t['p'], 'units', 'plus2', side=t['p']))

    def x_lizzy(self, t):
        self.push(self.pick(t['p'], 'hand_trash', 'free_any', {'type': 'Program', 'max_cost': 3}, optional=True, bottom=True))

    def c_brigitte(self, t):
        progs = [c['uid'] for c in self.players[t['p']]['hand'] if c['type'] == 'Program']
        if len(progs) < 2 or not any(not u['gear'] for u in self.players[1 - t['p']]['field']): return []
        return [{'skip': True}] + [{'targets': list(x)} for x in combinations(progs, 2)]
    def r_brigitte(self, t, x):
        if x.get('skip'): return
        for uid in x['targets']:
            c = self.card(uid)[0]; self.take(c); self.players[c['owner']]['trash'].append(c)
        self.push(self.pick(t['p'], 'units', 'bottom_unit', {'equipped': False}, side=1 - t['p']))

    def x_mox_play(self, t): self.push(self.pick(t['p'], 'units', 'must_attack', side=1 - t['p']))

    def x_malfini(self, t):
        c = self.unit(t['source']['uid'])
        if c is not None and c['ready']: self.spend(c, t['p'])
        self.push(self.pick(t['p'], 'units', 'spend_unit', side=1 - t['p']))

    def x_pacifica(self, t):
        if self.cred(t['p']) >= 0 and self.cred(t['p']) % 2 == 0:
            self.push(self.pick(t['p'], 'units', 'lock_ready', side=1 - t['p']))

    def x_placide(self, t): self.push(self.pick(t['p'], 'hand', 'placide_disc', {'type': 'Program'}, optional=True))
    def t_placide_disc(self, t, c):
        if c is None: return
        self.take(c); self.players[c['owner']]['trash'].append(c)
        self.push(self.pick(t['p'], 'units', 'bottom_unit', side=1 - t['p']))

    def x_royce_play(self, t):
        p = t['p']; limit = 3 if self.more_cred(p) else 2
        self.push(self.pick(p, 'units', 'defeat', {'max_power': limit}, side=1 - p))

    def x_viktor_pinch(self, t):
        p = t['p']
        if not any(u['uid'] != t['source']['uid'] for u in self.players[p]['field']): return
        self.push(self.pick(p, 'trash', 'free_any', {'type': 'Gear', 'max_cost': 2, 'cls': 'Cyberware'}, other_only=t['source']['uid']))

    def x_dragon_play(self, t):
        self.push(self.pick(t['p'], 'hand_trash', 'free_any', {'type': 'Unit', 'max_cost': 4}, optional=True, reach=True))

    def c_free_call(self, t):
        p = t['p']
        legends = [c for c in self.players[p]['legends'] if not c['face_up'] and (t.get('only') is None or c['uid'] == t['only'])]
        if t.get('look'):
            for c in self.players[p]['legends']:
                if not c['face_up']: self.know(p, c)
        return [{'skip': True}] + ([{'target': c['uid']} for c in legends] if not self.called[p] else [])

    # ------------------------------------------------------------------ Units: attack / end / defeated / blocker effects
    def x_sombrero_attack(self, t): self.push(self.task(t['p'], 'opay', cost=2, then='sombrero_pay', unit=t['source']['uid']))
    def t_sombrero_pay(self, t, paid):
        if paid: self.push(self.pick(t['p'], 'gigs', 'sombrero_gig', owner=t['p'], unit=t['unit'], only_max=True))
    def t_sombrero_gig(self, t, g):
        u = self.unit(t['unit'])
        if g is not None and u is not None: self.add_mod('power', u['uid'], g['value'])
    def x_evelyn_attack(self, t):
        p = t['p']; self.draw(p)
        if self.more_cred(p): self.push(self.discard_task(p))
    def x_jackie_attack(self, t):
        c = self.unit(t['source']['uid'])
        n = sum(v % 2 == 0 for v in self.gig_values(t['p']))
        if c is not None and n: self.add_mod('power', c['uid'], 2 * n)
    def x_panam_attack(self, t): self.push(self.discard_task(t['p'], after='panam_draw'))
    def t_panam_draw(self, t, c): self.draw(t['p'], self.legends_up(t['p']))
    def x_pepe_attack(self, t):
        if self.pairs(t['p']): self.push(self.pick(t['p'], 'legends_up', 'pepe_ready', {'cls': 'Merc'}, optional=True, left=2))
    def t_pepe_ready(self, t, c):
        if c is None: return
        if not self.blocked_flag(c, 'no_ready'): c['ready'] = True
        if t['left'] > 1:
            self.push(self.pick(t['p'], 'legends_up', 'pepe_ready', {'cls': 'Merc', 'not_uid': c['uid']}, optional=True, left=t['left'] - 1))
    def x_sketchy(self, t):
        p = t['p']; ids = self.look(p, 3)
        self.push(self.pick(p, 'look', 'to_hand', {'type': 'Gear'}, optional=True, look=ids), self.task(p, 'look_end', look=ids))
    def x_sasha_attack(self, t):
        p = t['p']
        if not self.players[p]['deck']: return
        c = self.players[p]['deck'].pop(); self.players[p]['hand'].append(c)
        u = self.unit(t['source']['uid'])
        if u is not None and c['cost']: self.add_mod('power', u['uid'], c['cost'])
    def x_embrace(self, t):
        p = t['p']; self.draw(p)
        if self.sc(p) < 20: self.push(self.discard_task(p))

    def x_cab_end(self, t):
        if ('stole', t['source']['uid']) in self.once: self.ready_eddies(t['p'], 1)
    def c_misty_end(self, t): return [{'mode': m} for m in ('Unit', 'Gear', 'Program', 'Legend')]
    def r_misty_end(self, t, x):
        p = t['p']
        if not self.players[p]['deck']: return
        c = self.players[p]['deck'].pop()
        if c['type'] == x['mode']: self.players[p]['hand'].append(c); self.ready_eddies(p, 1)
        else: self.players[p]['trash'].append(c)
    def x_kusanagi_end(self, t):
        c = self.unit(t['source']['uid'])
        if c is not None: self.to_hand(c)
    def x_muramasa_end(self, t):
        c = self.unit(t['source']['uid'])
        if c is not None and self.less_cred(t['p']) and not self.blocked_flag(c, 'no_ready'): c['ready'] = True
    def x_saul_end(self, t):
        self.push(self.pick(t['p'], 'units', 'saul_ready', {'ready': False}, side=t['p'], optional=True, left=3))
    def t_saul_ready(self, t, c):
        if c is None: return
        if not self.blocked_flag(c, 'no_ready'): c['ready'] = True
        if t['left'] > 1:
            self.push(self.pick(t['p'], 'units', 'saul_ready', {'ready': False}, side=t['p'], optional=True, left=t['left'] - 1))
    def x_roamer_end(self, t):
        if self.high_gigs(t['p']) >= 2: self.draw(t['p'])
    def x_panam_end(self, t):
        p = t['p']; equipped = [c for c in self.faceups(p) if c['gear']]
        if len(equipped) >= 5:
            for c in equipped:
                if not self.blocked_flag(c, 'no_ready'): c['ready'] = True

    def x_negotiators_block(self, t): self.push(self.discard_task(1 - t['p']))
    def x_llorona_block(self, t): self.push(self.task(t['p'], 'adjust', low=0, high=3))
    def x_goro_loot(self, t): self.push(self.pick(t['p'], 'hand', 'goro_discard', optional=True))
    def t_goro_discard(self, t, c):
        if c is None: return
        self.take(c); self.players[c['owner']]['trash'].append(c); self.draw(t['p'])

    def x_caliber_def(self, t):
        p = t['p']; self.push(self.discard_task(1 - p, after='caliber_more', friend=p))
    def t_caliber_more(self, t, c):
        if c['cost'] is not None and c['cost'] in self.gig_values(t['friend']): self.push(self.discard_task(t['p']))
    def x_jackie_def(self, t): self.draw(t['p'], sum(v % 2 == 1 for v in self.gig_values(t['p'])))
    def x_screw_def(self, t):
        self.push(self.pick(t['p'], 'trash', 'to_hand', {'type': 'Unit', 'not_uid': t['source']['uid']}))
    def x_tbug_def(self, t):
        p = t['p']
        for c in self.players[p]['legends']:
            if not c['face_up']: self.know(p, c)
        self.push(self.task(p, 'free_call'))
    def x_sasha_def(self, t): self.push(self.discard_task(1 - t['p']))
    def x_river_search(self, t):
        p = t['p']; ids = self.look(p, 2)
        self.push(self.pick(p, 'look', 'trash_look', look=ids), self.task(p, 'look_end', look=ids, mode='top'))
    def t_trash_look(self, t, c):
        if c is not None: self.take(c); self.players[c['owner']]['trash'].append(c)
    def x_rita_loot(self, t):
        self.draw(t['p']); self.push(self.discard_task(t['p']))
    def x_meredith(self, t): self.push(self.pick(t['p'], 'trash', 'to_hand', optional=True))
    def x_jpour(self, t):
        self.push(self.task(t['p'], 'adjust', low=-2, high=0, side=t['p'], then='jpour'))
    def t_jpour(self, t, g):
        if g is not None and g['value'] == 1: self.draw(t['p'])
    def x_judy_bd(self, t): self.push(self.pick(t['p'], 'units', 'plus1', side=t['p']))

    def c_kerry_choice(self, t):
        return [{'mode': 'keep'}, {'mode': 'reroll'}]
    def r_kerry_choice(self, t, x):
        p = t['p']; g = self.gig(t['gig'])[1]
        if x['mode'] == 'reroll' and g is not None: g['value'] = self.rng.randint(1, g['sides'])
        if g is not None and g['value'] in (1, g['sides']): self.draw(p, 3 if g['sides'] == 20 else 1)

    # ------------------------------------------------------------------ Programs
    def ext_program_tasks(self, p, c):
        slug = c['id']; src = {'source': c}
        t = lambda op, **kw: self.task(p, op, source=c, **kw)
        R = 1 - p
        if slug == 'all-is-lost': return [t('trash_find', n=3, then='to_hand', spec={'type': 'Unit'})]
        if slug == 'appetite-for-destruction': return [self.pick(p, 'units', 'appetite_set', side=p)]
        if slug == 'bonnie-and-clyde': return [self.pick(p, 'units', 'bonnie', {'max_power': 4}, side=R)]
        if slug == 'carnage-at-the-colosseum': return [self.pick(p, 'units', 'defeat', {'lt_friendly_max': p}, side=R)]
        if slug == 'cyberpsychosis': return [self.pick(p, 'units', 'cyber', {'equipped': True})]
        if slug == 'fool-on-the-hill': return [t('fool_reveal')]
        if slug == 'gunpoint-diplomacy': return [self.pick(p, 'units', 'gunpoint', side=p)]
        if slug == 'live-with-the-aftermath':
            return [self.pick(p, 'units', 'defeat', side=p), self.pick(R, 'units', 'defeat', side=R)]
        if slug == 'over-the-edge': return [self.pick(p, 'units', 'defeat', {'max_power_d20': p})]
        if slug == 'shattered-memories': return [t('shattered')]
        if slug == 'synapse-burnout': return [self.pick(p, 'units', 'synapse', side=p)]
        if slug == 'the-heist': return [t('trash_find', n=4, then='heist', spec={'type': 'Gear'})]
        if slug == 'three-mouths-one-desire': return [t('three_mouths')]
        if slug == 'unlikely-bond': return [self.pick(p, 'units', 'bond', {'ready': True}, side=p)]
        if slug == 'we-gotta-live-together':
            return [self.pick(p, 'trash', 'free_unit_more', {'type': 'Unit', 'max_cost': 3}, optional=True, left=2)]
        raise ValueError('No Program handler ' + slug)

    def t_appetite_set(self, t, c):
        if c is not None: self.add_mod('appetite', c['uid'])

    def t_bonnie(self, t, c):
        p = t['p']
        if c is None: return
        self.t_defeat(t, c)
        if len(self.players[1 - p]['gigs']) >= len(self.players[p]['gigs']) + 2:
            self.push(self.pick(p, 'units', 'defeat', {'max_power': 4}, side=1 - p, optional=True))

    def t_cyber(self, t, c):
        if c is None: return
        self.add_mod('power', c['uid'], 3 * len(c['gear'])); self.add_mod('cyber', c['uid'])

    def x_fool_reveal(self, t):
        p = t['p']; ids = self.look(p, 2)
        if ids: self.push(self.task(1 - p, 'fool_choice', look=ids, owner=p))
    def c_fool_choice(self, t):
        names = [self.card(u)[0]['name'] for u in t['look']]
        return [{'mode': 'hand', 'cards': names}, {'mode': 'trash', 'cards': names}]
    def r_fool_choice(self, t, x):
        owner = t['owner']
        for uid in t['look']:
            c = self.card(uid)[0]; self.take(c)
            self.players[owner]['hand' if x['mode'] == 'hand' else 'trash'].append(c)
        if x['mode'] == 'trash': self.draw(owner, 2)

    def t_gunpoint(self, t, c):
        if c is None: return
        p = t['p']
        if self.less_cred(p):
            self.push(self.task(1 - p, 'gunpoint_choice', unit=c['uid']))
        else:
            self.add_mod('attack_ready', c['uid']); self.add_mod('power', c['uid'], 3)
    def c_gunpoint_choice(self, t): return [{'mode': 'attack_ready'}, {'mode': 'power'}]
    def r_gunpoint_choice(self, t, x):
        c = self.unit(t['unit'])
        if c is None: return
        if x['mode'] == 'power': self.add_mod('power', c['uid'], 3)
        else: self.add_mod('attack_ready', c['uid'])

    def x_shattered(self, t):
        p = t['p']; total = 0
        for q in (p, 1 - p):
            hand = self.players[q]['hand']; total += len(hand)
            self.players[q]['trash'] += hand; self.players[q]['hand'] = []
        self.push(self.task(p, 'shatter_draw'), self.task(1 - p, 'shatter_draw'), self.task(p, 'shatter_end', total=total))
    def c_shatter_draw(self, t): return [{'mode': 'draw'}, {'mode': 'skip'}]
    def r_shatter_draw(self, t, x):
        if x['mode'] == 'draw': self.draw(t['p'], 5)
    def x_shatter_end(self, t):
        if t['total'] in self.gig_values(t['p']): self.draw(t['p'], 2)

    def t_synapse(self, t, c):
        if c is not None: self.add_mod('fight_legends', c['uid'])

    def t_heist(self, t, c):
        p = t['p']
        if c is None: return
        if c['cost'] in self.gig_values(p) and self.hosts(p):
            self.push(self.task(p, 'heist_mode', gear=c['uid']))
        else: self.take(c); self.players[c['owner']]['hand'].append(c)
    def c_heist_mode(self, t):
        c = self.card(t['gear'])[0]
        return [{'mode': 'hand', 'name': c['name']}, {'mode': 'play', 'name': c['name']}]
    def r_heist_mode(self, t, x):
        c = self.card(t['gear'])[0]; p = t['p']; self.take(c)
        if x['mode'] == 'hand': self.players[c['owner']]['hand'].append(c)
        else: self.players[p]['resolving'].append(c); self.free_play(p, c)

    def x_three_mouths(self, t):
        p = t['p']; ids = self.look(p, 3)
        if ids:
            self.push(self.pick(p, 'look', 'to_hand_more', optional=False, look=ids, more=1 + self.minimum(p)),
                      self.task(p, 'look_end', look=ids))

    def t_bond(self, t, c):
        if c is None: return
        self.bottom(c); self.push(self.pick(t['p'], 'units', 'bottom_unit', {'ready': False}, side=1 - t['p']))

    # ------------------------------------------------------------------ Jackie Welles: Mama's Favorite
    def x_jackie_prompt(self, t):
        u = t['source']
        if self.unit(u['uid']) is None: return
        self.push(self.task(t['p'], 'opay', cost=1, then='jackie_swap', unit=u['uid']))

    def t_jackie_swap(self, t, paid):
        u = self.unit(t['unit'])
        jackie = next((x for x in self.faceups(t['p']) if x['id'] == 'jackie-welles-mama-s-favorite'), None)
        if paid and jackie is not None: self.defeat(jackie, t['p'], force=True)
        elif u is not None: self.defeat(u, t['p'], force=True)

    def t_safety_set(self, t, c):
        if c is not None: self.add_mod('safety', c['uid'])

    # ------------------------------------------------------------------ The Relic: Experimental Biochip
    def x_relic(self, t):
        p = t['p']; host = t['source']
        self.push(self.pick(p, 'trash', 'free_unit', {'type': 'Unit', 'max_cost': 9, 'not_uid': host['uid']}),
                  self.task(p, 'relic_bottom', host=host['uid']))

    def x_relic_bottom(self, t):
        c = self.card(t['host'])[0]
        if c is not None and self.card(t['host'])[2] == 'trash':
            self.take(c); c.update(ready=True, face_up=True, lag=False); self.players[c['owner']]['deck'].insert(0, c)

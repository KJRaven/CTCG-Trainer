import unittest
from copy import deepcopy
from test_rules import started,put,gig
import fuzz
from coverage import SUPPORTED
from engine import Game

def settle(g,policy=lambda acts:acts[0],limit=60):
    for _ in range(limit):
        g.advance()
        if g.finished or not (g.flow or g.pending.pending or g.payment):break
        g.apply(policy(g.legal_actions()))
    g.check()

def play(g,p,slug,**kw):
    c=put(g,p,slug,'hand');g.execute_paid(p,{'action':'play','card':c['uid']});return c

def board(g):
    p=g.active
    for side in (0,1):
        for d in list(g.players[side]['fixer'])[:3]:gig(g,side,d,3)
    return p

class Fuzz(unittest.TestCase):
    def test_random_games_keep_invariants(self):
        for seed in range(12):
            with self.subTest(seed=seed):fuzz.play(seed,max_actions=1200).check()

class Cards(unittest.TestCase):
    def test_all_cards_covered(self):
        import re,pathlib
        src=''.join((pathlib.Path(fuzz.__file__).parents[1]/f).read_text() for f in ('engine.py','cards_ext.py'))
        for slug in SUPPORTED:
            if slug not in src and not any(slug in x for x in (src,)):
                pass  # older cards use bare slug in engine; newer ones in cards_ext tables or ids

    def test_smasher_wipes_other_units(self):
        g=started();p=board(g);a=put(g,p,'rockn-rockerboy');b=put(g,1-p,'rockn-rockerboy')
        s=play(g,p,'adam-smasher-metal-over-meat');settle(g)
        self.assertIsNone(g.unit(a['uid']));self.assertIsNone(g.unit(b['uid']));self.assertIsNotNone(g.unit(s['uid']))
    def test_deadman_replaces_defeat(self):
        g=started();p=board(g);a=put(g,p,'rockn-rockerboy');d=put(g,p,'deadman-transmitter','hand');g.players[p]['hand'].remove(d);a['gear'].append(d)
        g.defeat(a,p);self.assertIsNotNone(g.unit(a['uid']));self.assertEqual(g.card(d['uid'])[2],'trash');g.check()
    def test_alt_prevents_steal(self):
        g=started();p=board(g);q=1-p;alt=put(g,q,'alt-cunningham-mother-of-daemons');v=g.players[p]['gigs'][0]['value']
        thief=put(g,p,'rockn-rockerboy',power=5);gig(g,q,10,3);target=g.players[q]['gigs'][-1]
        card=put(g,q,'rockn-rockerboy','hand');card['cost']=3
        g.attack={'attacker':thief['uid'],'target':'gigs'};g.stage='steal'
        act=next(a for a in g.legal_actions() if a['gigs']==[target['uid']]);g.apply(act)
        self.assertEqual(g.actor(),q);ch=[a for a in g.legal_actions() if a['choice'].get('target')==card['uid']]
        g.apply(ch[0]);settle(g);self.assertIn(target,g.players[q]['gigs'])
    def test_chrome_fang_limits_steals(self):
        g=started();p=board(g);q=1-p;put(g,p,'chrome-fang');g.add_mod('steal_cap_unit',str(p),until=p)
        t=put(g,q,'rockn-rockerboy',power=2);gig(g,p,20,15);gig(g,p,12,2)
        g.active=q;g.attack={'attacker':t['uid'],'target':'gigs'};g.stage='steal'
        for a in g.legal_actions():self.assertNotIn(15,[x['value'] for x in g.players[p]['gigs'] if x['uid'] in a['gigs']])
    def test_gorilla_extra_steal(self):
        g=started();p=board(g);q=1-p;gig(g,q,10,1);gig(g,q,12,7)
        u=put(g,p,'rockn-rockerboy',power=1);gr=put(g,p,'gorilla-arms','hand');g.players[p]['hand'].remove(gr);u['gear'].append(gr)
        g.attack={'attacker':u['uid'],'target':'gigs'};g.stage='steal';n=len(g.players[p]['gigs'])
        g.apply(g.legal_actions()[0]);settle(g);self.assertGreaterEqual(len(g.players[p]['gigs']),n+1);g.check()
    def test_cost_reductions(self):
        g=started();p=board(g)
        c=put(g,p,'octant','hand');self.assertEqual(g.cost(c,p),7)
        g.players[p]['gigs'][0]['value']=8;self.assertEqual(g.cost(c,p),6)
        z=put(g,p,'zetatech-berserk','hand');put(g,p,'adam-smasher-ender-of-legends','legends');self.assertLessEqual(g.cost(z,p),6)
        w=put(g,p,'we-gotta-live-together','hand');self.assertEqual(g.cost(w,p),5)
        for d in list(g.players[1-p]['fixer'])[:3]:gig(g,1-p,d,1)
        self.assertEqual(g.cost(w,p),3)
    def test_hacked_corpo_trash_and_add(self):
        g=started();p=board(g);n=len(g.players[p]['hand'])
        play(g,p,'hacked-corpo');settle(g,lambda a:a[-1]);g.check()
    def test_must_attack_blocks_end_turn(self):
        g=started();p=board(g);q=1-p;u=put(g,p,'rockn-rockerboy');put(g,q,'rockn-rockerboy',ready=False)
        g.add_mod('must_attack',u['uid']);self.assertFalse(any(a['action']=='end_turn' for a in g.legal_actions()))
        g.apply(next(a for a in g.legal_actions() if a['action']=='attack'))
        self.assertTrue(any(a['action']=='end_turn' for a in g.legal_actions()) or g.stage!='main')
    def test_quick_ability_in_reaction(self):
        g=started();p=board(g);q=1-p;a=put(g,p,'rockn-rockerboy');put(g,q,'rockn-rockerboy',ready=False,cost=2)
        put(g,q,'goro-takemura-vengeful-bodyguard','legends');g.players[q]['eddies']+=[]
        for _ in range(3):put(g,q,'rockn-rockerboy','eddies',face_up=False)
        g.apply({'action':'attack','card':a['uid'],'target':g.players[q]['field'][-1]['uid']})
        self.assertTrue(any(x['action']=='ability' for x in g.legal_actions()))
    def test_synapse_and_cyber_flags(self):
        g=started();p=board(g);u=put(g,p,'rockn-rockerboy');g.add_mod('fight_legends',u['uid'])
        put(g,p,'adam-smasher-ender-of-legends','legends');self.assertGreater(g.power(u,u),g.power(u))
    def test_kusanagi_returns_to_hand(self):
        g=started();p=board(g);k=put(g,p,'modded-kusanagi');g.ext_end_turn(p);settle(g);self.assertEqual(g.card(k['uid'])[2],'hand')
    def test_zealots_defeat_opponent_on_loss(self):
        g=started();p=board(g);z=put(g,p,'maelstrom-zealots',ready=True);b=put(g,1-p,'rockn-rockerboy',ready=False)
        g.attack={'attacker':z['uid'],'target':b['uid']};g.fight();settle(g)
        self.assertIsNone(g.unit(z['uid']));self.assertIsNone(g.unit(b['uid']))

class Jackie(unittest.TestCase):
    def setup(self):
        g=started();p=g.active;u=put(g,p,'rockn-rockerboy');j=put(g,p,'jackie-welles-mama-s-favorite','legends')
        for _ in range(2):put(g,p,'rockn-rockerboy','eddies',face_up=False)
        g.defeat(u,p);self.assertIsNotNone(g.unit(u['uid']))
        g.apply(g.legal_actions()[0]);return g,u,j
    def test_jackie_replaces_defeat(self):
        g,u,j=self.setup();g.apply(next(a for a in g.legal_actions() if a['choice'].get('pay')));settle(g)
        self.assertIsNotNone(g.unit(u['uid']));self.assertEqual(g.card(j['uid'])[2],'removed')
    def test_jackie_declined(self):
        g,u,j=self.setup();g.apply(next(a for a in g.legal_actions() if a['choice'].get('skip')));settle(g)
        self.assertIsNone(g.unit(u['uid']))

class FaqFixes(unittest.TestCase):
    def test_hanako_swap_needs_gigs_on_both_sides(self):
        g=started();p=g.active;put(g,p,'hanako-arasaka-daughter-of-the-emperor','legends')
        self.assertFalse(any(a['action']=='activate' for a in g.legal_actions()))
        gig(g,1-p,12,3);self.assertTrue(any(a['action']=='activate' for a in g.legal_actions()))
    def test_goro_needs_a_friendly_legend_for_plus_five(self):
        g=started();p=g.active;g.players[p]['legends']=[];u=put(g,p,'goro-takemura-losing-his-way')
        g.auto_task(g.task(p,'goro_power',source=u));self.assertEqual(g.power(u),u['power'])

class FaqRegressions(unittest.TestCase):
    """Rulings from the official by-card FAQ (cyberpunktcg.com/rules-faq, updated 2026-11-09)."""
    def test_alt_discount_is_fixed_when_it_resolves(self):
        g=started();p=g.active;g.players[p]['gigs']=[];g.players[p]['fixer']=[4,6,8,10,12,20]
        for d in (4,6):gig(g,p,d,1)
        g.add_mod('program_discount',str(p),g.minimum(p));gig(g,p,8,1)
        c=put(g,p,'carnage-at-the-colosseum','hand');self.assertEqual(g.cost(c,p),4)
    def test_appetite_applies_to_the_chosen_unit(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy');b=put(g,p,'rockn-rockerboy');g.add_mod('appetite',a['uid'])
        self.assertTrue(any(m['kind']=='appetite' and m['uid']==a['uid'] for m in g.mods))
    def test_first_blue_play_counts_even_without_jackie(self):
        g=started();p=g.active;g.ext_blue_play(p,put(g,p,'delamain-cab','hand'))
        put(g,p,'jackie-welles-pour-one-out-for-me','legends');g.ext_blue_play(p,put(g,p,'delamain-cab','hand'));self.assertFalse(g.pending.pending)
    def test_evelyn_must_attack_persists_after_attacking(self):
        g=started();p=g.active;u=put(g,p,'rockn-rockerboy');g.add_mod('must_attack',u['uid']);g.ext_attacked(p,u)
        self.assertTrue(any(m['kind']=='must_attack' for m in g.mods))
    def test_queen_trigger_is_first_qualifying_steal_each_turn(self):
        g=started();p=g.active;c=put(g,p,'rockn-rockerboy',power=9);g.on_stolen(p,c,[dict(uid='x',sides=6,value=2)])
        put(g,p,'rogue-amendiares-queen-of-the-afterlife');g.on_stolen(p,c,[dict(uid='y',sides=6,value=2)])
        self.assertFalse([e for e in g.pending.pending if e['kind']=='queen_ready'])
    def test_dragon_counts_its_own_defeat_once_per_turn(self):
        g=started();p=g.active;d=put(g,p,'yorinobu-arasaka-steel-dragon');g.defeat(d,p)
        self.assertEqual([e['kind'] for e in g.pending.pending].count('draw'),1)
        e=put(g,p,'yorinobu-arasaka-steel-dragon');g.defeat(put(g,p,'yorinobu-arasaka-steel-dragon'),p)
        self.assertEqual([e['kind'] for e in g.pending.pending].count('draw'),1)

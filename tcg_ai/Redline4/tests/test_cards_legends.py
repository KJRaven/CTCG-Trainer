"""Per-card tests: every supported Legend checked against its printed rules text."""
import unittest
from cardkit import *
from coverage import LEGENDS


class Coverage(unittest.TestCase):
    def test_every_supported_legend_has_a_test_here(self):
        src = open(__file__).read()
        self.assertEqual([s for s in sorted(LEGENDS) if "'" + s + "'" not in src], [])


class LegendBasics(unittest.TestCase):
    def test_only_quick_abilities_can_be_used_while_reacting(self):
        """Abilities without {Quick} are main-phase only."""
        quick = {'dum-dum-maelstrom-triggerman': 'boost', 'goro-takemura-vengeful-bodyguard': 'blocker_grant', 'river-ward-detective-on-the-hunt': 'free_gear'}
        slow = ['alt-cunningham-soulkiller-architect', 'dexter-deshawn-off-the-grid', 'evelyn-parker-beautiful-enigma', 'johnny-silverhand-rocking-renegade',
                'judy-a-lvarez-braindance-maestro', 'padre-man-of-the-cross', 'panam-palmer-nomad-cavalry', 'wakako-okada-peace-and-harmony']
        for slug in slow + sorted(quick):
            with self.subTest(slug=slug):
                g, p, q = new(); gigs(g, p, (6, 2)); gigs(g, q, (8, 3)); eddies(g, p, 4); l = legend(g, p, slug); u = field(g, p, 'psycho-squad', cost=3); equip(g, u, 'mantis-blades')
                equip(g, l, 'mantis-blades'); field(g, p, 'psycho-squad'); hand(g, p, 'mantis-blades'); hand(g, p, 'detonate'); put(g, p, 'trust-no-one', 'trash'); field(g, q, 'psycho-squad', ready=False)
                main = {a['key'] for a in g.legal_actions() if a['action'] == 'ability' and a['card'] == l['uid']}; self.assertTrue(main, slug)
                a = field(g, q, 'rockn-rockerboy'); g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
                react = {x['key'] for x in g.legal_actions() if x['action'] == 'ability' and x['card'] == l['uid']}
                self.assertEqual(bool(react), slug in quick)
    def test_go_solo_legends_become_ready_units_that_can_attack(self):
        """{Go Solo} (Pay this Legend's cost to play it as a ready Unit. It can attack this turn.
        If it leaves the field, remove it from the game.)"""
        for slug in sorted(s for s in LEGENDS if CAT[s]['go_solo']):
            with self.subTest(slug=slug):
                c = CAT[slug]; g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, c['cost']); l = legend(g, p, slug)
                act = next(a for a in g.legal_actions() if a['action'] == 'go_solo' and a['card'] == l['uid']); self.assertEqual(act['cost'], c['cost'])
                g.apply(act); drive(g)
                u = g.unit(l['uid']); self.assertIsNotNone(u); self.assertEqual(g.power(u), c['power']); self.assertTrue(u['ready'])
                self.assertTrue(g.can_attack(u, p, 'gigs')); self.assertEqual(ready_eddies(g, p), 0)
                g.defeat(u, p); drive(g); self.assertEqual(zone(g, l), 'removed')

    def test_go_solo_not_offered_when_unaffordable(self):
        g, p, q = new(); l = legend(g, p, 'adam-smasher-ender-of-legends'); eddies(g, p, 7)
        self.assertFalse(any(a['action'] == 'go_solo' for a in g.legal_actions()))
        eddies(g, p, 2); self.assertTrue(any(a['action'] == 'go_solo' for a in g.legal_actions()))

    def test_legend_may_be_spent_to_help_pay_for_its_own_go_solo(self):
        """Rules FAQ (general): 'Can I spend a Legend for an Eddie when playing it with its own Go Solo? Yes'; CR 5.7.2 and 11.11.1.
        Adam Smasher costs 9, so 8 ready Eddies plus the Legend itself is enough."""
        g, p, q = new(); legend(g, p, 'adam-smasher-ender-of-legends'); eddies(g, p, 8)
        self.assertTrue(any(a['action'] == 'go_solo' for a in g.legal_actions()))

    def test_call_costs_one_and_only_once_per_turn(self):
        """Call a Legend (pay 1 €$ to turn a face-down Legend face up; once per turn)."""
        for slug in sorted(s for s in LEGENDS if 'Call' in CAT[s]['ability_markers']):
            with self.subTest(slug=slug):
                g, p, q = new(); eddies(g, p, 2); a = legend(g, p, slug, up=False); b = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False)
                acts = [x for x in g.legal_actions() if x['action'] == 'call' and x['card'] == a['uid']]; self.assertEqual([x['cost'] for x in acts], [1])
                g.apply(acts[0]); drive(g); self.assertTrue(card(g, a['uid'])['face_up']); self.assertTrue(g.called[p])
                self.assertFalse(any(x['action'] == 'call' for x in g.legal_actions()))

    def test_face_up_legend_cannot_be_called(self):
        g, p, q = new(); eddies(g, p, 2); legend(g, p, 'lucyna-kushinada-fresh-beginnings')
        self.assertFalse(any(x['action'] == 'call' for x in g.legal_actions()))


class AdamSmasherEnderOfLegends(unittest.TestCase):
    """{Go Solo} ... {Play} Defeat a rival Unit."""
    def test_play_defeats_a_rival_unit_only(self):
        g, p, q = new(); mine = field(g, p, 'rockn-rockerboy'); a = field(g, q, 'rockn-rockerboy'); b = field(g, q, 'psycho-squad')
        l = legend(g, p, 'adam-smasher-ender-of-legends'); g.execute_paid(p, {'action': 'go_solo', 'card': l['uid']}); g.advance()
        self.assertEqual(targets(g), {a['uid'], b['uid']}); drive(g, {'target': a['uid']})
        self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(b['uid'])); self.assertIsNotNone(g.unit(mine['uid']))


class AltCunninghamSoulkillerArchitect(unittest.TestCase):
    """{Spend} Your next Program this turn plays for -1 €$ for each friendly min Gig, to a minimum of 1 €$.
    1 €$, {Spend} Play a Program from your trash. Bottom-deck it after you play it. (You still pay its cost.)"""
    def test_next_program_discount(self):
        g, p, q = new(); gigs(g, p, (4, 1), (6, 1), (8, 5)); l = legend(g, p, 'alt-cunningham-soulkiller-architect')
        reaper = hand(g, p, 'don-t-fear-the-reaper'); cheap = hand(g, p, 'trust-no-one'); self.assertEqual(g.cost(reaper, p), 7)
        ability(g, 'discount', l['uid']); self.assertFalse(card(g, l['uid'])['ready'])
        self.assertEqual(g.cost(card(g, reaper['uid']), p), 5); self.assertEqual(g.cost(card(g, cheap['uid']), p), 1)      # minimum 1

    def test_discount_is_used_up_by_the_next_program(self):
        g, p, q = new(); gigs(g, p, (4, 1), (6, 1)); l = legend(g, p, 'alt-cunningham-soulkiller-architect'); ability(g, 'discount', l['uid'])
        cast(g, p, 'trust-no-one', 'skip'); other = hand(g, p, 'don-t-fear-the-reaper'); self.assertEqual(g.cost(other, p), 7)

    def test_discount_does_not_carry_to_next_turn(self):
        g, p, q = new(); gigs(g, p, (4, 1), (6, 1)); l = legend(g, p, 'alt-cunningham-soulkiller-architect'); ability(g, 'discount', l['uid'])
        pass_turn(g); pass_turn(g); self.assertEqual(g.cost(hand(g, p, 'don-t-fear-the-reaper'), p), 7)
        self.assertTrue(card(g, l['uid'])['ready'])

    def test_replay_from_trash_then_bottom_deck(self):
        g, p, q = new(); gigs(g, p, (6, 4)); eddies(g, p, 3); l = legend(g, p, 'alt-cunningham-soulkiller-architect'); prog = put(g, p, 'trust-no-one', 'trash')
        a = ability(g, 'replay', l['uid'], {'gig': gid(g, p, 6), 'value': 2}, program=prog['uid']); self.assertEqual(a['cost'], 2)     # 1 + its cost 1
        self.assertEqual(ready_eddies(g, p), 1); self.assertFalse(card(g, l['uid'])['ready']); self.assertEqual(val(g, gid(g, p, 6)), 2)
        self.assertEqual(g.players[p]['deck'][0]['uid'], prog['uid']); self.assertEqual(zone(g, prog), 'deck'); g.check()

    def test_replay_needs_the_money(self):
        g, p, q = new(); eddies(g, p, 1); legend(g, p, 'alt-cunningham-soulkiller-architect'); put(g, p, 'trust-no-one', 'trash')
        self.assertFalse(any(a['action'] == 'ability' and a['key'] == 'replay' for a in g.legal_actions()))
        eddies(g, p, 1); self.assertTrue(any(a['action'] == 'ability' and a['key'] == 'replay' for a in g.legal_actions()))


class DexterDeShawnOffTheGrid(unittest.TestCase):
    """{Call} Choose one effect. Give a friendly Unit +2 power this turn. // Draw 1.  {Spend}: Increase a Gig by up to 2."""
    def test_call_power(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); call(g, p, 'dexter-deshawn-off-the-grid', {'mode': 'power'}, {'target': u['uid']})
        self.assertEqual(g.power(g.unit(u['uid'])), 8)

    def test_call_draw(self):
        g, p, q = new(); n = hand_n(g, p); call(g, p, 'dexter-deshawn-off-the-grid', {'mode': 'draw'}); self.assertEqual(hand_n(g, p), n + 1)

    def test_power_mode_may_be_chosen_with_no_friendly_unit(self):
        """FAQ: you may choose the +2 power mode even with no friendly Unit."""
        g, p, q = new(); field(g, q, 'psycho-squad'); c = legend(g, p, 'dexter-deshawn-off-the-grid', up=False)
        g.execute_paid(p, {'action': 'call', 'card': c['uid']}); self.assertEqual({o['mode'] for o in options(g)}, {'draw', 'power'})

    def test_spend_increase_by_up_to_two(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (8, 8)); l = legend(g, p, 'dexter-deshawn-off-the-grid'); g.advance()
        a = next(x for x in g.legal_actions() if x['action'] == 'ability' and x['key'] == 'increase'); g.apply(a)
        opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 6)}, {4, 5}); self.assertFalse([o for o in opts if o['gig'] == gid(g, q, 8)])    # already at the d8's max
        drive(g, {'gig': gid(g, p, 6), 'value': 5}); self.assertEqual(val(g, gid(g, p, 6)), 5); self.assertFalse(card(g, l['uid'])['ready'])


class DumDumMaelstromTriggerman(unittest.TestCase):
    """{Call} You may defeat a friendly Gear. If you do, draw 2. Otherwise, draw 1.
    {Quick} 1 €$, {Spend} Give a friendly Unit +1 power this turn for each of its equipped Gear."""
    def test_call_defeat_gear_draws_two(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); gear = equip(g, u, 'mantis-blades'); n = hand_n(g, p)
        call(g, p, 'dum-dum-maelstrom-triggerman', {'target': gear['uid']}); self.assertEqual(zone(g, gear), 'trash'); self.assertEqual(hand_n(g, p), n + 2)

    def test_call_declined_or_no_gear_draws_one(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); gear = equip(g, u, 'mantis-blades'); n = hand_n(g, p)
        call(g, p, 'dum-dum-maelstrom-triggerman', 'skip'); self.assertEqual(zone(g, gear), 'field'); self.assertEqual(hand_n(g, p), n + 1)
        g2, p2, q2 = new(); n2 = hand_n(g2, p2); call(g2, p2, 'dum-dum-maelstrom-triggerman'); self.assertEqual(hand_n(g2, p2), n2 + 1)

    def test_call_can_defeat_only_my_gear(self):
        g, p, q = new(); mine = equip(g, field(g, p, 'psycho-squad'), 'mantis-blades'); theirs = equip(g, field(g, q, 'psycho-squad'), 'mantis-blades')
        c = legend(g, p, 'dum-dum-maelstrom-triggerman', up=False); g.execute_paid(p, {'action': 'call', 'card': c['uid']}); self.assertEqual(targets(g), {mine['uid']})

    def test_quick_boost_per_equipped_gear(self):
        g, p, q = new(); eddies(g, p, 1); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades'); equip(g, u, 'sandevistan'); bare = field(g, p, 'psycho-squad')
        l = legend(g, p, 'dum-dum-maelstrom-triggerman'); base = g.power(u)
        ability(g, 'boost', l['uid'], {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), base + 2); self.assertEqual(ready_eddies(g, p), 0)

    def test_boost_needs_an_equipped_unit_and_is_quick(self):
        g, p, q = new(); eddies(g, p, 1); field(g, p, 'psycho-squad'); legend(g, p, 'dum-dum-maelstrom-triggerman')
        self.assertTrue(any(a['action'] == 'ability' for a in g.legal_actions()))     # FAQ: may choose a Unit with no Gear
        equip(g, g.players[p]['field'][0], 'mantis-blades'); self.assertTrue(any(a['action'] == 'ability' for a in g.legal_actions()))
        a = field(g, q, 'psycho-squad'); gigs(g, p, (6, 2)); g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
        self.assertTrue(any(x['action'] == 'ability' and x['key'] == 'boost' for x in g.legal_actions()))


class EvelynParkerBeautifulEnigma(unittest.TestCase):
    """When a friendly CORPO or GANGER Unit steals 1 or more Gigs, ready 1 Eddie.
    1 €$, {Spend} A rival Unit must attack next turn if it can."""
    def steal_with(self, slug, power=None):
        g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, 3, ready=False); legend(g, p, 'evelyn-parker-beautiful-enigma')
        u = field(g, p, slug, **({} if power is None else {'power': power})); attack(g, u['uid'], 'gigs'); return g, p

    def test_corpo_and_ganger_units_ready_an_eddie(self):
        for slug in ('goro-takemura-losing-his-way', 'animals-wrecker'):
            with self.subTest(slug=slug):
                g, p = self.steal_with(slug); self.assertEqual(ready_eddies(g, p), 1)

    def test_other_units_do_not(self):
        g, p = self.steal_with('rockn-rockerboy'); self.assertEqual(ready_eddies(g, p), 0)

    def test_needs_an_actual_steal(self):
        g, p = self.steal_with('sketchy-ripper'); self.assertEqual(ready_eddies(g, p), 0)             # Ganger, but power 0 steals nothing

    def test_must_attack_next_turn(self):
        g, p, q = new(); gigs(g, p, (6, 3)); eddies(g, p, 1); l = legend(g, p, 'evelyn-parker-beautiful-enigma'); r = field(g, q, 'psycho-squad'); other = field(g, q, 'psycho-squad')
        ability(g, 'must_attack', l['uid'], {'target': r['uid']}); self.assertFalse(card(g, l['uid'])['ready'])
        pass_turn(g); self.assertFalse(any(a['action'] == 'end_turn' for a in g.legal_actions()))
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'attack' and a['card'] == r['uid'])); drive(g)
        g.apply({'action': 'end_reactions'}); g.apply(g.legal_actions()[0]); drive(g)
        self.assertTrue(any(a['action'] == 'end_turn' for a in g.legal_actions()))
        pass_turn(g); self.assertFalse(any(m['kind'] == 'must_attack' for m in g.mods))

    def test_must_attack_only_if_it_can(self):
        g, p, q = new(); eddies(g, p, 1); l = legend(g, p, 'evelyn-parker-beautiful-enigma'); r = field(g, q, 'ruthless-lowlife')       # nothing it is able to attack
        ability(g, 'must_attack', l['uid'], {'target': r['uid']}); pass_turn(g); self.assertTrue(any(a['action'] == 'end_turn' for a in g.legal_actions()))


class GoroTakemuraHandsUnclean(unittest.TestCase):
    """{Go Solo} ... {Blocker}"""
    def test_solo_unit_can_block(self):
        g, p, q = new(); gigs(g, p, (6, 3)); a = field(g, q, 'rockn-rockerboy'); l = legend(g, p, 'goro-takemura-hands-unclean')
        g.execute_paid(p, {'action': 'go_solo', 'card': l['uid']}); g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
        g.unit(l['uid'])['lag'] = False
        self.assertEqual({x['card'] for x in g.legal_actions() if x['action'] == 'block'}, {l['uid']})


class GoroTakemuraVengefulBodyguard(unittest.TestCase):
    """{Quick} 1 €$, {Spend} Give a friendly Unit with cost 4 or less {Blocker} this turn. If you control a value-pair of Gigs, also give it +1 power this turn.
    When a friendly Unit uses {Blocker}, you may discard 1. If you do, draw 1."""
    def test_grants_blocker_to_cheap_units_only(self):
        g, p, q = new(); eddies(g, p, 1); l = legend(g, p, 'goro-takemura-vengeful-bodyguard'); cheap = field(g, p, 'psycho-squad'); dear = field(g, p, 'rockn-rockerboy')
        self.assertFalse(g.blocker(cheap)); a = next(x for x in g.legal_actions() if x['action'] == 'ability'); g.apply(a)
        self.assertEqual(targets(g), {cheap['uid']}); drive(g, {'target': cheap['uid']})
        self.assertTrue(g.blocker(g.unit(cheap['uid']))); self.assertFalse(g.blocker(g.unit(dear['uid']))); self.assertEqual(g.power(g.unit(cheap['uid'])), 6)           # no value-pair: no +1

    def test_plus_one_power_with_a_value_pair(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 3)); eddies(g, p, 1); l = legend(g, p, 'goro-takemura-vengeful-bodyguard'); u = field(g, p, 'psycho-squad')
        ability(g, 'blocker_grant', l['uid'], {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), 7)

    def test_discard_then_draw_when_a_unit_blocks(self):
        g, p, q = new(); gigs(g, q, (6, 3)); legend(g, q, 'goro-takemura-vengeful-bodyguard'); b = field(g, q, 'secondhand-bombus'); a = field(g, p, 'rockn-rockerboy')
        d = hand(g, q, 'rockn-rockerboy'); hand(g, q, 'mantis-blades'); n = hand_n(g, q)
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'block', 'card': b['uid']}); drive(g, {'target': d['uid']})
        self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, q), n)                   # discarded 1, drew 1

    def test_declining_the_discard_draws_nothing(self):
        g, p, q = new(); gigs(g, q, (6, 3)); legend(g, q, 'goro-takemura-vengeful-bodyguard'); b = field(g, q, 'secondhand-bombus'); a = field(g, p, 'rockn-rockerboy')
        hand(g, q, 'rockn-rockerboy'); n = hand_n(g, q); g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g)
        g.apply({'action': 'block', 'card': b['uid']}); drive(g, 'skip'); self.assertEqual(hand_n(g, q), n)

    def test_ability_is_quick(self):
        g, p, q = new(); eddies(g, p, 1); legend(g, p, 'goro-takemura-vengeful-bodyguard'); field(g, p, 'psycho-squad')
        a = field(g, q, 'psycho-squad'); gigs(g, p, (6, 2)); g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
        self.assertTrue(any(x['action'] == 'ability' for x in g.legal_actions()))


class HanakoArasakaDaughterOfTheEmperor(unittest.TestCase):
    """{Spend} Swap a friendly Gig with a rival Gig.  At the start of your turn, draw 1 for each friendly value-pair of Gigs."""
    def test_swap_a_friendly_gig_with_a_rival_gig(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 5)); gigs(g, q, (10, 9)); l = legend(g, p, 'hanako-arasaka-daughter-of-the-emperor')
        g.apply({'action': 'activate', 'card': l['uid']}); self.assertEqual(len(options(g)), 2)             # 2 friendly x 1 rival
        drive(g, {'a': gid(g, p, 8), 'b': gid(g, q, 10)})
        self.assertEqual(stolen_uids(g, p), {gid(g, p, 6), gid(g, q, 10)}); self.assertEqual(stolen_uids(g, q), {gid(g, p, 8)}); self.assertFalse(card(g, l['uid'])['ready'])

    def test_start_of_turn_draw_per_pair(self):
        for gs, extra in (([(6, 3), (8, 3)], 1), ([(4, 3), (6, 3), (8, 3), (10, 3)], 2), ([(6, 3), (8, 4)], 0)):
            with self.subTest(gigs=gs):
                g, p, q = new(); gigs(g, p, *gs); legend(g, p, 'hanako-arasaka-daughter-of-the-emperor'); n = hand_n(g, p)
                pass_turn(g); pass_turn(g); self.assertEqual(hand_n(g, p), n + 1 + extra)             # +1 normal draw

    def test_face_down_hanako_does_nothing(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 3)); legend(g, p, 'hanako-arasaka-daughter-of-the-emperor', up=False); n = hand_n(g, p)
        pass_turn(g); pass_turn(g); self.assertEqual(hand_n(g, p), n + 1)


class JackieWellesPourOneOutForMe(unittest.TestCase):
    """The first time you play a Blue Unit or Blue Gear each turn, you may decrease a friendly Gig by up to 2. If it becomes a min Gig, draw 1."""
    def test_blue_unit_decrease_and_draw_on_min(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (8, 5)); legend(g, p, 'jackie-welles-pour-one-out-for-me'); n = hand_n(g, p)
        cast_open(g, p, 'delamain-cab')
        opts = [o for o in options(g) if 'gig' in o]; self.assertEqual({o['gig'] for o in opts}, {gid(g, p, 6)}); self.assertEqual({o['value'] for o in opts}, {1, 2})
        drive(g, {'value': 1}); self.assertEqual(hand_n(g, p), n + 1)

    def test_no_draw_unless_it_becomes_a_min_gig(self):
        g, p, q = new(); gigs(g, p, (6, 4)); legend(g, p, 'jackie-welles-pour-one-out-for-me'); n = hand_n(g, p)
        cast(g, p, 'delamain-cab', {'value': 2}); self.assertEqual(hand_n(g, p), n); self.assertEqual(val(g, gid(g, p, 6)), 2)

    def test_blue_gear_triggers_too_but_only_the_first_each_turn(self):
        g, p, q = new(); gigs(g, p, (6, 5), (8, 5)); legend(g, p, 'jackie-welles-pour-one-out-for-me'); h = field(g, p, 'psycho-squad')
        cast(g, p, 'netwatch-netdriver', {'gig': gid(g, p, 6), 'value': 3}, host=h); self.assertEqual(val(g, gid(g, p, 6)), 3)
        cast_open(g, p, 'delamain-cab'); self.assertFalse(g.flow or g.pending.pending)                   # second Blue card: nothing asked

    def test_non_blue_cards_do_not_trigger(self):
        g, p, q = new(); gigs(g, p, (6, 4)); legend(g, p, 'jackie-welles-pour-one-out-for-me'); cast_open(g, p, 'riding-nomad'); self.assertFalse(g.flow or g.pending.pending)


class JackieWellesMamasFavorite(unittest.TestCase):
    """{Go Solo} If a friendly Unit would be defeated, you may pay 1 €$ to defeat this Legend instead. (Remove it from the game.)"""
    def test_pay_one_to_save_a_unit(self):
        g, p, q = new(); eddies(g, p, 2); j = legend(g, p, 'jackie-welles-mama-s-favorite'); u = field(g, p, 'psycho-squad')
        g.defeat(u, p); drive(g, {'pay': True}); self.assertIsNotNone(g.unit(u['uid'])); self.assertEqual(zone(g, j), 'removed'); self.assertEqual(ready_eddies(g, p), 1); g.check()

    def test_declining_lets_the_unit_be_defeated(self):
        g, p, q = new(); eddies(g, p, 2); j = legend(g, p, 'jackie-welles-mama-s-favorite'); u = field(g, p, 'psycho-squad')
        g.defeat(u, p); drive(g, 'skip'); self.assertIsNone(g.unit(u['uid'])); self.assertEqual(zone(g, j), 'legends'); self.assertEqual(ready_eddies(g, p), 2)

    def test_applies_to_units_in_a_lost_fight_and_to_equipped_units(self):
        g, p, q = new(); eddies(g, p, 2); j = legend(g, p, 'jackie-welles-mama-s-favorite'); u = field(g, p, 'psycho-squad', power=1); equip(g, u, 'mantis-blades')
        t = field(g, q, 'rockn-rockerboy', ready=False); attack(g, u['uid'], t['uid'], post=[{'pay': True}])
        self.assertIsNotNone(g.unit(u['uid'])); self.assertEqual(zone(g, j), 'removed')

    def test_only_protects_friendly_units(self):
        g, p, q = new(); eddies(g, p, 2); eddies(g, q, 2); legend(g, p, 'jackie-welles-mama-s-favorite'); r = field(g, q, 'psycho-squad'); g.defeat(r, q); drive(g)
        self.assertIsNone(g.unit(r['uid']))
        g.defeat(legend(g, p, 'lucyna-kushinada-fresh-beginnings'), p); self.assertFalse(g.pending.pending)               # a Legend is not a Unit

    def test_a_face_down_jackie_does_nothing(self):
        g, p, q = new(); eddies(g, p, 2); legend(g, p, 'jackie-welles-mama-s-favorite', up=False); u = field(g, p, 'psycho-squad'); g.defeat(u, p); self.assertIsNone(g.unit(u['uid']))
        self.assertFalse(g.pending.pending)

    def test_nothing_to_pay_with_no_prompt(self):
        g, p, q = new(); j = legend(g, p, 'jackie-welles-mama-s-favorite', ready=False); u = field(g, p, 'psycho-squad'); g.defeat(u, p); self.assertIsNone(g.unit(u['uid']))
        self.assertFalse(g.pending.pending)


class JohnnySilverhandRockingRenegade(unittest.TestCase):
    """2 €$, {Spend} A friendly Unit can attack spent rival Units the turn it's played. If it's a ROCKER Unit, also give it +2 power this turn.
    This effect costs -1 €$ for each friendly Gig with 8+ value."""
    def test_cost_reduced_by_high_gigs(self):
        for gs, cost in (([], 2), ([(8, 8)], 1), ([(8, 8), (12, 9), (6, 6)], 0)):
            with self.subTest(gigs=gs):
                g, p, q = new(); gigs(g, p, *gs); eddies(g, p, 2); legend(g, p, 'johnny-silverhand-rocking-renegade'); field(g, p, 'psycho-squad')
                self.assertEqual([a['cost'] for a in g.legal_actions() if a['action'] == 'ability'], [cost])

    def test_unit_can_attack_spent_units_the_turn_it_is_played_but_not_gigs(self):
        g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, 2); l = legend(g, p, 'johnny-silverhand-rocking-renegade'); u = field(g, p, 'psycho-squad', lag=True)
        spent = field(g, q, 'psycho-squad', ready=False); ready = field(g, q, 'psycho-squad'); other = field(g, p, 'psycho-squad', lag=True)
        self.assertFalse(g.can_attack(u, p, spent['uid'])); ability(g, 'renegade', l['uid'], {'target': u['uid']}); u = g.unit(u['uid'])
        self.assertTrue(g.can_attack(u, p, spent['uid'])); self.assertFalse(g.can_attack(u, p, 'gigs')); self.assertFalse(g.can_attack(u, p, ready['uid']))
        self.assertFalse(g.can_attack(g.unit(other['uid']), p, spent['uid'])); self.assertEqual(g.power(u), 6); self.assertEqual(ready_eddies(g, p), 0)

    def test_rocker_gets_plus_two(self):
        g, p, q = new(); eddies(g, p, 2); l = legend(g, p, 'johnny-silverhand-rocking-renegade'); u = field(g, p, 'rockn-rockerboy')
        ability(g, 'renegade', l['uid'], {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), 10)


class JudyAlvarezBraindanceMaestro(unittest.TestCase):
    """When you play a BRAINDANCE Program, give a friendly Unit +1 power this turn.
    {Spend} Trash the top card of your deck. If it's a Program, you may add it to your hand."""
    def test_braindance_program_gives_plus_one(self):
        g, p, q = new(); gigs(g, p, (6, 3)); legend(g, p, 'judy-a-lvarez-braindance-maestro'); u = field(g, p, 'psycho-squad')
        cast(g, p, 'trust-no-one', 'skip', {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), 7)

    def test_other_programs_do_not(self):
        g, p, q = new(); legend(g, p, 'judy-a-lvarez-braindance-maestro'); u = field(g, p, 'psycho-squad'); cast(g, p, 'detonate'); self.assertEqual(g.power(g.unit(u['uid'])), 6)

    def test_spend_trash_top_and_take_a_program(self):
        g, p, q = new(); l = legend(g, p, 'judy-a-lvarez-braindance-maestro'); ids = top(g, p, 'detonate'); n = hand_n(g, p)
        ability(g, 'mill', l['uid'], {'target': ids[0]}); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand'); self.assertEqual(hand_n(g, p), n + 1)

    def test_spend_may_decline_a_program(self):
        g, p, q = new(); l = legend(g, p, 'judy-a-lvarez-braindance-maestro'); ids = top(g, p, 'detonate'); ability(g, 'mill', l['uid'], 'skip')
        self.assertEqual(zone(g, {'uid': ids[0]}), 'trash')

    def test_spend_non_program_just_trashed(self):
        g, p, q = new(); l = legend(g, p, 'judy-a-lvarez-braindance-maestro'); ids = top(g, p, 'riding-nomad'); n = hand_n(g, p)
        ability(g, 'mill', l['uid']); self.assertEqual(zone(g, {'uid': ids[0]}), 'trash'); self.assertEqual(hand_n(g, p), n)


class KerryEurodyneAxeAttitudeAudience(unittest.TestCase):
    """When you roll in a Gig from your fixer area, you may ignore the result and reroll it once.
    When you roll a min or max value on a Gig, draw 1. If it's a d20, draw 3 instead."""
    def roll(self, results, picks, sides=6, keep=((4, 2),)):
        g, p, q = new(); gigs(g, p, *[(s, 2) for s in (4, 6, 8, 10, 12, 20) if s != sides]); legend(g, p, 'kerry-eurodyne-axe-attitude-audience')
        g.stage = 'roll'; g.rng.queue = list(results); n = hand_n(g, p)
        g.apply({'action': 'roll', 'sides': sides}); drive(g, *picks); return g, p, hand_n(g, p) - n, val(g, f'g{p}:{sides}')

    def test_min_and_max_draw_one(self):
        self.assertEqual(self.roll([1], [{'mode': 'keep'}])[2], 1); self.assertEqual(self.roll([6], [{'mode': 'keep'}])[2], 1)

    def test_middle_value_draws_nothing(self):
        self.assertEqual(self.roll([3], [{'mode': 'keep'}])[2], 0)

    def test_d20_max_draws_three(self):
        self.assertEqual(self.roll([20], [{'mode': 'keep'}], sides=20)[2], 3); self.assertEqual(self.roll([1], [{'mode': 'keep'}], sides=20)[2], 3)

    def test_reroll_replaces_the_result(self):
        g, p, drew, value = self.roll([1, 4], [{'mode': 'reroll'}]); self.assertEqual((drew, value), (0, 4))     # the 1 was ignored: no draw
        g, p, drew, value = self.roll([3, 6], [{'mode': 'reroll'}]); self.assertEqual((drew, value), (1, 6))

    def test_only_one_reroll(self):
        g, p, drew, value = self.roll([2, 3, 6], [{'mode': 'reroll'}]); self.assertEqual(value, 3)

    def test_not_for_gigs_that_were_not_rolled_in(self):
        g, p, q = new(); legend(g, p, 'kerry-eurodyne-axe-attitude-audience'); gigs(g, p, (6, 3)); n = hand_n(g, p); g.adjust(gid(g, p, 6), 6); self.assertEqual(hand_n(g, p), n)


class LucynaKushinadaFreshBeginnings(unittest.TestCase):
    """{Call}: Draw 1. If you control 2 or more min Gigs, draw 2 instead."""
    def test_draws(self):
        for gs, drew in (([(6, 3)], 1), ([(6, 1), (8, 5)], 1), ([(6, 1), (8, 1)], 2), ([(6, 1), (8, 1), (10, 1)], 2)):
            with self.subTest(gigs=gs):
                g, p, q = new(); gigs(g, p, *gs); n = hand_n(g, p); call(g, p, 'lucyna-kushinada-fresh-beginnings'); self.assertEqual(hand_n(g, p), n + drew)

    def test_rival_min_gigs_do_not_count(self):
        g, p, q = new(); gigs(g, p, (6, 1)); gigs(g, q, (6, 1), (8, 1)); n = hand_n(g, p); call(g, p, 'lucyna-kushinada-fresh-beginnings'); self.assertEqual(hand_n(g, p), n + 1)


class MuamarReyesElCapitan(unittest.TestCase):
    """{Call} Choose one effect. A friendly Unit can't be defeated in a fight this turn. // Draw 1.  {Spend} Adjust a Gig by 1."""
    def test_call_draw(self):
        g, p, q = new(); n = hand_n(g, p); call(g, p, 'muamar-reyes-el-capita-n', {'mode': 'draw'}); self.assertEqual(hand_n(g, p), n + 1)

    def test_call_protect_a_unit_from_fight_defeat(self):
        g, p, q = new(); a = field(g, p, 'psycho-squad', power=1); b = field(g, p, 'psycho-squad', power=1); t = field(g, q, 'rockn-rockerboy', ready=False)
        call(g, p, 'muamar-reyes-el-capita-n', {'mode': 'protect', 'target': a['uid']}); attack(g, a['uid'], t['uid'])
        self.assertIsNotNone(g.unit(a['uid']))
        t2 = field(g, q, 'rockn-rockerboy', ready=False); attack(g, b['uid'], t2['uid']); self.assertIsNone(g.unit(b['uid']))        # unprotected unit still dies

    def test_protection_is_not_against_other_defeat_effects(self):
        g, p, q = new(); a = field(g, p, 'psycho-squad'); call(g, p, 'muamar-reyes-el-capita-n', {'mode': 'protect', 'target': a['uid']}); g.defeat(g.unit(a['uid']), p)
        self.assertIsNone(g.unit(a['uid']))

    def test_protection_ends_with_the_turn(self):
        g, p, q = new(); a = field(g, p, 'psycho-squad', power=1); call(g, p, 'muamar-reyes-el-capita-n', {'mode': 'protect', 'target': a['uid']})
        pass_turn(g); pass_turn(g); t = field(g, q, 'rockn-rockerboy', ready=False); attack(g, a['uid'], t['uid']); self.assertIsNone(g.unit(a['uid']))

    def test_spend_adjusts_by_exactly_one(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 1)); gigs(g, q, (10, 10)); l = legend(g, p, 'muamar-reyes-el-capita-n')
        g.apply({'action': 'activate', 'card': l['uid']}); opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({(o['gig'], o['value']) for o in opts}, {(gid(g, p, 6), 2), (gid(g, p, 6), 4), (gid(g, p, 8), 2), (gid(g, q, 10), 9)})
        self.assertFalse(any(o.get('skip') for o in options(g)))                    # "Adjust a Gig by 1" is not "up to"
        drive(g, {'gig': gid(g, q, 10), 'value': 9}); self.assertEqual(val(g, gid(g, q, 10)), 9); self.assertFalse(card(g, l['uid'])['ready'])


class PadreManOfTheCross(unittest.TestCase):
    """{Call} Choose one effect. Spend a rival Unit. // Draw 1.  {Spend} Set a player's Gig to the same value as another player's Gig."""
    def test_call_spend_rival_unit(self):
        g, p, q = new(); r = field(g, q, 'psycho-squad'); mine = field(g, p, 'psycho-squad')
        call(g, p, 'padre-man-of-the-cross', {'mode': 'spend'}, {'target': r['uid']}); self.assertFalse(g.unit(r['uid'])['ready']); self.assertTrue(g.unit(mine['uid'])['ready'])

    def test_call_draw(self):
        g, p, q = new(); n = hand_n(g, p); call(g, p, 'padre-man-of-the-cross', {'mode': 'draw'}); self.assertEqual(hand_n(g, p), n + 1)

    def test_spend_sets_across_players_only(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 7)); gigs(g, q, (10, 5)); l = legend(g, p, 'padre-man-of-the-cross')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == 'setgig')); opts = [o for o in options(g) if 'gig' in o]
        self.assertNotIn({'gig': gid(g, p, 6), 'value': 7}, opts)                       # same player: not allowed
        self.assertIn({'gig': gid(g, p, 6), 'value': 5}, opts); self.assertIn({'gig': gid(g, q, 10), 'value': 7}, opts)   # either direction
        drive(g, {'gig': gid(g, q, 10), 'value': 7}); self.assertEqual(val(g, gid(g, q, 10)), 7)


class PanamPalmerNomadCavalry(unittest.TestCase):
    """2 €$, {Spend} Move a Gear from this Legend to an unequipped friendly Unit. If you do, ready that Unit.
    At the end of your turn, if 5 or more friendly Units and/or Legends are equipped, ready them."""
    def test_move_gear_and_ready_the_unit(self):
        g, p, q = new(); eddies(g, p, 2); l = legend(g, p, 'panam-palmer-nomad-cavalry'); gear = equip(g, l, 'mantis-blades')
        u = field(g, p, 'psycho-squad', ready=False); busy = field(g, p, 'psycho-squad'); equip(g, busy, 'sandevistan')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == 'move_gear')); drive(g, {'target': gear['uid']})
        self.assertEqual([x['id'] for x in g.unit(u['uid'])['gear']], ['mantis-blades']); self.assertTrue(g.unit(u['uid'])['ready'])
        self.assertEqual(card(g, l['uid'])['gear'], []); self.assertEqual(ready_eddies(g, p), 0)

    def test_only_unequipped_units_are_targets(self):
        g, p, q = new(); eddies(g, p, 2); l = legend(g, p, 'panam-palmer-nomad-cavalry'); gear = equip(g, l, 'mantis-blades')
        bare = field(g, p, 'psycho-squad'); busy = field(g, p, 'psycho-squad'); equip(g, busy, 'sandevistan'); field(g, q, 'psycho-squad')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == 'move_gear')); options(g)
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'effect'))
        self.assertEqual(targets(g), {bare['uid']})

    def test_needs_a_gear_to_move_and_a_target(self):
        g, p, q = new(); eddies(g, p, 2); l = legend(g, p, 'panam-palmer-nomad-cavalry'); field(g, p, 'psycho-squad')
        self.assertFalse(any(a['action'] == 'ability' for a in g.legal_actions()))

    def test_end_of_turn_ready_with_five_equipped(self):
        g, p, q = new(); l = legend(g, p, 'panam-palmer-nomad-cavalry', ready=False); equip(g, l, 'mantis-blades')
        us = [field(g, p, 'psycho-squad', ready=False) for _ in range(4)]
        for u in us: equip(g, u, 'mantis-blades')
        extra = field(g, p, 'psycho-squad', ready=False); g.apply({'action': 'end_turn'}); drive(g)
        self.assertTrue(all(g.unit(u['uid'])['ready'] for u in us)); self.assertTrue(card(g, l['uid'])['ready']); self.assertFalse(g.unit(extra['uid'])['ready'])

    def test_four_equipped_is_not_enough(self):
        g, p, q = new(); l = legend(g, p, 'panam-palmer-nomad-cavalry', ready=False); equip(g, l, 'mantis-blades')
        us = [field(g, p, 'psycho-squad', ready=False) for _ in range(3)]
        for u in us: equip(g, u, 'mantis-blades')
        g.apply({'action': 'end_turn'}); drive(g); self.assertFalse(any(g.unit(u['uid'])['ready'] for u in us)); self.assertFalse(card(g, l['uid'])['ready'])


class RiverWardDetectiveOnTheHunt(unittest.TestCase):
    """{Quick} {Spend} Play a Gear with cost 2 or less from your hand for free.
    When a friendly equipped Unit is defeated, search the top 2 cards of your deck and trash 1."""
    def test_free_gear_cost_two_or_less(self):
        g, p, q = new(); l = legend(g, p, 'river-ward-detective-on-the-hunt'); u = field(g, p, 'psycho-squad'); cheap = hand(g, p, 'mantis-blades'); dear = hand(g, p, 'sandevistan')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == 'free_gear')); self.assertEqual(targets(g), {cheap['uid']})
        drive(g, {'target': cheap['uid']}, {'target': u['uid']})
        self.assertEqual([x['id'] for x in g.unit(u['uid'])['gear']], ['mantis-blades']); self.assertFalse(card(g, l['uid'])['ready']); self.assertEqual(zone(g, dear), 'hand')

    def test_can_equip_a_legend_and_costs_nothing(self):
        g, p, q = new(); l = legend(g, p, 'river-ward-detective-on-the-hunt'); other = legend(g, p, 'lucyna-kushinada-fresh-beginnings'); cheap = hand(g, p, 'mantis-blades')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability')); drive(g, {'target': cheap['uid']}, {'target': other['uid']})
        self.assertEqual([x['id'] for x in card(g, other['uid'])['gear']], ['mantis-blades'])

    def test_search_top_two_trash_one_when_equipped_unit_defeated(self):
        g, p, q = new(); legend(g, p, 'river-ward-detective-on-the-hunt'); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades'); ids = top(g, p, 'riding-nomad', 'detonate')
        g.defeat(g.unit(u['uid']), p); drive(g, {'target': ids[1]})
        self.assertEqual(zone(g, {'uid': ids[1]}), 'trash'); self.assertEqual(g.players[p]['deck'][-1]['uid'], ids[0]); self.assertEqual(g.players[p]['resolving'], []); g.check()

    def test_not_for_unequipped_units(self):
        g, p, q = new(); legend(g, p, 'river-ward-detective-on-the-hunt'); u = field(g, p, 'psycho-squad'); g.defeat(u, p); self.assertFalse(g.pending.pending)

    def test_not_for_rival_units(self):
        g, p, q = new(); legend(g, p, 'river-ward-detective-on-the-hunt'); u = field(g, q, 'psycho-squad'); equip(g, u, 'mantis-blades'); g.defeat(u, q); self.assertFalse(g.pending.pending)


class RogueAmendiaresPreemSolo(unittest.TestCase):
    """When a friendly Legend steals a Gig, if its value is even, draw 1. If its value is odd, a Rival discards 1."""
    def steal(self, value, slug='goro-takemura-hands-unclean'):
        g, p, q = new(); gigs(g, q, (8, value)); legend(g, p, 'rogue-amendiares-preem-solo'); hand(g, q, 'rockn-rockerboy'); hand(g, q, 'psycho-squad')
        solo(g, p, slug); self.n = hand_n(g, p); post = [{'target': g.players[q]['hand'][0]['uid']}] if value % 2 else []
        attack(g, g.players[p]['field'][0]['uid'], 'gigs', post=post); return g, p, q

    def test_even_value_draws(self):
        g, p, q = self.steal(4); self.assertEqual(hand_n(g, p), self.n + 1); self.assertEqual(hand_n(g, q), 2)

    def test_odd_value_makes_a_rival_discard(self):
        g, p, q = self.steal(5); self.assertEqual(hand_n(g, p), self.n); self.assertEqual(hand_n(g, q), 1)

    def test_units_do_not_trigger_it(self):
        g, p, q = new(); gigs(g, q, (8, 4)); legend(g, p, 'rogue-amendiares-preem-solo'); u = field(g, p, 'psycho-squad'); n = hand_n(g, p)
        attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n)


class RoyceMaelstromPsychoOnTheEdge(unittest.TestCase):
    """{Go Solo} ... During your turn, this Legend has +2 power for each of its equipped Gear."""
    def test_power_scales_with_gear_on_my_turn_only(self):
        g, p, q = new(); u = g.unit(solo(g, p, 'royce-psycho-on-the-edge')); self.assertEqual(g.power(u), 6)
        equip(g, u, 'mantis-blades'); equip(g, u, 'sandevistan')          # gear power 2 + 2 = 4, plus 2 x 2
        self.assertEqual(g.power(u), 6 + 4 + 4); g.active = q; self.assertEqual(g.power(u), 6 + 4)


class SaburoArasakaStubbornPatriarch(unittest.TestCase):
    """Friendly ARASAKA Units have +1 power while attacking."""
    def test_bonus_for_arasaka_attackers_only(self):
        g, p, q = new(); legend(g, p, 'saburo-arasaka-stubborn-patriarch'); a = field(g, p, 'goro-takemura-losing-his-way'); o = field(g, p, 'psycho-squad'); rival = field(g, q, 'augmented-negotiators')
        self.assertEqual(g.power(a), 4)
        g.attack = {'attacker': a['uid'], 'target': 'gigs'}; self.assertEqual(g.power(a), 5)
        g.attack = {'attacker': o['uid'], 'target': 'gigs'}; self.assertEqual(g.power(o), 6); self.assertEqual(g.power(a), 4)
        g.attack = {'attacker': rival['uid'], 'target': 'gigs'}; self.assertEqual(g.power(rival), 2)

    def test_defending_arasaka_unit_gets_nothing(self):
        g, p, q = new(); legend(g, p, 'saburo-arasaka-stubborn-patriarch'); d = field(g, p, 'goro-takemura-losing-his-way'); a = field(g, q, 'psycho-squad')
        g.attack = {'attacker': a['uid'], 'target': d['uid']}; self.assertEqual(g.power(d), 4)

    def test_face_down_saburo_does_nothing(self):
        g, p, q = new(); legend(g, p, 'saburo-arasaka-stubborn-patriarch', up=False); a = field(g, p, 'goro-takemura-losing-his-way'); g.attack = {'attacker': a['uid'], 'target': 'gigs'}
        self.assertEqual(g.power(a), 4)


class SashaYakovlevaWontLetYouDown(unittest.TestCase):
    """{Go Solo} {Attack} Reveal the top card of your deck and add it to your hand. This Unit gains power equal to that card's cost this turn. {Defeated} A Rival discards 1."""
    def test_attack_draws_top_card_and_gains_its_cost_as_power(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = solo(g, p, 'sasha-yakovleva-won-t-let-you-down'); ids = top(g, p, 'riding-nomad'); n = hand_n(g, p)
        g.apply({'action': 'attack', 'card': u, 'target': 'gigs'}); drive(g)
        self.assertEqual(zone(g, {'uid': ids[0]}), 'hand'); self.assertEqual(hand_n(g, p), n + 1); self.assertEqual(g.power(g.unit(u)), 5)

    def test_power_gain_follows_the_revealed_cards_cost(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = solo(g, p, 'sasha-yakovleva-won-t-let-you-down'); top(g, p, 'zetatech-berserk')
        g.apply({'action': 'attack', 'card': u, 'target': 'gigs'}); drive(g); self.assertEqual(g.power(g.unit(u)), 6)

    def test_defeated_makes_a_rival_discard(self):
        g, p, q = new(); u = solo(g, p, 'sasha-yakovleva-won-t-let-you-down'); d = hand(g, q, 'rockn-rockerboy'); hand(g, q, 'psycho-squad')
        g.defeat(g.unit(u), p); drive(g, {'target': d['uid']}); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, q), 1)


class VStreetkid(unittest.TestCase):
    """{Call} Trash 3. Then, add 1 BRAINDANCE Program from your trash to your hand."""
    def test_trash_three_then_take_a_braindance_program_from_trash(self):
        g, p, q = new(); old = put(g, p, 'peace-offering', 'trash'); det = put(g, p, 'detonate', 'trash'); ids = top(g, p, 'trust-no-one', 'riding-nomad', 'floor-it')
        c = legend(g, p, 'v-streetkid', up=False); d = len(g.players[p]['deck']); g.execute_paid(p, {'action': 'call', 'card': c['uid']}); self.assertEqual(targets(g), {old['uid'], ids[0]})
        drive(g, {'target': ids[0]}); self.assertEqual(len(g.players[p]['deck']), d - 3); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand')
        self.assertEqual({zone(g, det), zone(g, {'uid': ids[1]}), zone(g, {'uid': ids[2]})}, {'trash'})

    def test_nothing_to_add_without_a_braindance_program(self):
        g, p, q = new(); top(g, p, 'riding-nomad', 'detonate', 'floor-it'); n = hand_n(g, p); call(g, p, 'v-streetkid'); self.assertEqual(hand_n(g, p), n)


class ViktorVektorSitDownAndRelax(unittest.TestCase):
    """{Call} Search the top 5 cards of your deck. Reveal up to 2 Gears with cost 2 or less and add them to your hand. Bottom-deck the rest in a random order."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p = self.g, self.p
        self.ids = top(g, p, 'mantis-blades', 'riding-nomad', 'kiroshi-optics', 'sandevistan', 'detonate', 'floor-it'); self.n = hand_n(g, p)
        self.c = legend(g, p, 'viktor-vektor-sit-down-and-relax', up=False); self.d = len(g.players[p]['deck'])

    def test_up_to_two_cheap_gears(self):
        g, p = self.g, self.p; g.execute_paid(p, {'action': 'call', 'card': self.c['uid']})
        self.assertEqual(targets(g), {self.ids[0], self.ids[2]}); drive(g, {'target': self.ids[0]}, {'target': self.ids[2]})
        self.assertEqual({zone(g, {'uid': i}) for i in (self.ids[0], self.ids[2])}, {'hand'}); self.assertEqual(hand_n(g, p), self.n + 2)
        self.assertEqual({x['uid'] for x in g.players[p]['deck'][:3]}, {self.ids[1], self.ids[3], self.ids[4]})       # the rest went to the bottom
        self.assertEqual(g.players[p]['deck'][-1]['uid'], self.ids[5]); self.assertEqual(len(g.players[p]['deck']), self.d - 2)

    def test_may_take_fewer(self):
        g, p = self.g, self.p; call(g, p, self.c, {'target': self.ids[0]}, 'skip'); self.assertEqual(hand_n(g, p), self.n + 1)

    def test_may_take_none(self):
        g, p = self.g, self.p; call(g, p, self.c, 'skip'); self.assertEqual(hand_n(g, p), self.n)


class WakakoOkadaPeaceAndHarmony(unittest.TestCase):
    """{Call} Choose one effect. Give a rival Unit -2 power this turn. // Draw 1.  {Spend}: Decrease a Gig by up to 2."""
    def test_call_minus_two(self):
        g, p, q = new(); r = field(g, q, 'psycho-squad'); mine = field(g, p, 'psycho-squad')
        call(g, p, 'wakako-okada-peace-and-harmony', {'mode': 'power'}, {'target': r['uid']}); self.assertEqual(g.power(g.unit(r['uid'])), 4); self.assertEqual(g.power(g.unit(mine['uid'])), 6)

    def test_call_draw(self):
        g, p, q = new(); n = hand_n(g, p); call(g, p, 'wakako-okada-peace-and-harmony', {'mode': 'draw'}); self.assertEqual(hand_n(g, p), n + 1)

    def test_power_mode_may_be_chosen_with_no_rival_unit(self):
        """FAQ: you may choose the -2 power mode even with no rival Unit."""
        g, p, q = new(); field(g, p, 'psycho-squad'); c = legend(g, p, 'wakako-okada-peace-and-harmony', up=False); g.execute_paid(p, {'action': 'call', 'card': c['uid']})
        self.assertEqual({o['mode'] for o in options(g)}, {'draw', 'power'})

    def test_spend_decrease_by_up_to_two(self):
        g, p, q = new(); gigs(g, p, (6, 4)); gigs(g, q, (8, 2)); l = legend(g, p, 'wakako-okada-peace-and-harmony')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'ability' and a['key'] == 'decrease')); opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 6)}, {2, 3}); self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, q, 8)}, {1})
        drive(g, {'gig': gid(g, p, 6), 'value': 2}); self.assertEqual(val(g, gid(g, p, 6)), 2); self.assertFalse(card(g, l['uid'])['ready'])


class YorinobuArasakaEmbracingDestruction(unittest.TestCase):
    """The first time a friendly ARASAKA Unit attacks each turn, draw 1. Then, if you have less than 20 ☆ (Street Cred), discard 1."""
    def test_draw_then_discard_when_under_twenty(self):
        g, p, q = new(); gigs(g, q, (6, 3)); gigs(g, p, (6, 4)); legend(g, p, 'yorinobu-arasaka-embracing-destruction'); u = field(g, p, 'goro-takemura-losing-his-way'); d = hand(g, p, 'riding-nomad'); n = hand_n(g, p)
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); drive(g, {'target': d['uid']}); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, p), n)    # +1 -1

    def test_no_discard_at_twenty_or_more(self):
        g, p, q = new(); gigs(g, q, (6, 3)); gigs(g, p, (20, 20)); legend(g, p, 'yorinobu-arasaka-embracing-destruction'); u = field(g, p, 'goro-takemura-losing-his-way'); hand(g, p, 'riding-nomad'); n = hand_n(g, p)
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); drive(g); self.assertEqual(hand_n(g, p), n + 1)

    def test_only_first_attack_each_turn_and_only_arasaka(self):
        g, p, q = new(); gigs(g, q, (6, 3), (8, 3), (10, 3)); gigs(g, p, (20, 20)); legend(g, p, 'yorinobu-arasaka-embracing-destruction')
        a = field(g, p, 'goro-takemura-losing-his-way'); b = field(g, p, 'goro-takemura-losing-his-way'); o = field(g, p, 'psycho-squad'); n = hand_n(g, p)
        attack(g, o['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n)
        attack(g, a['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n + 1)
        attack(g, b['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n + 1)


class VCorporateExile(unittest.TestCase):
    """{Go Solo} (covered by LegendBasics.test_go_solo_legends_become_ready_units_that_can_attack)"""
    def test_stats(self):
        g, p, q = new(); u = g.unit(solo(g, p, 'v-corporate-exile')); self.assertEqual(g.power(u), 8); self.assertIn('Corpo', u['classifications'])


class PlayLegendByCost(unittest.TestCase):
    """Rules FAQ: 'Can I play a Legend to the field from the Legends area without using {Go Solo}? Yes, as long as the Legend has a
    numeric cost value, you may pay its cost to play it to the field. It enters the field with lag, and in the same orientation it was
    in the Legends area.'  CR 4.5, 4.5.1 (same orientation), 4.5.2 (Lag), 4.5.3 (Null cost cannot be played), 5.7.5."""
    SLUG = 'goro-takemura-hands-unclean'

    def acts(self, g, kind='play_legend'):
        return [a for a in g.legal_actions() if a['action'] == kind]

    def test_offered_for_every_costed_legend_at_its_printed_cost(self):
        for slug in sorted(s for s in LEGENDS if CAT[s]['cost'] is not None):
            with self.subTest(slug=slug):
                g, p, q = new(); eddies(g, p, CAT[slug]['cost']); l = legend(g, p, slug)
                self.assertEqual(self.acts(g), [{'action': 'play_legend', 'card': l['uid'], 'cost': CAT[slug]['cost']}])

    def test_enters_with_lag_ready_and_cannot_attack_unlike_go_solo(self):
        g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, 5); l = legend(g, p, self.SLUG)
        g.apply(self.acts(g)[0]); drive(g)
        u = g.unit(l['uid']); self.assertIsNotNone(u); self.assertEqual(zone(g, l), 'field'); self.assertEqual(ready_eddies(g, p), 0)
        self.assertTrue(u['lag']); self.assertTrue(u['ready']); self.assertFalse(g.can_attack(u, p, 'gigs'))
        self.assertEqual(g.power(u), CAT[self.SLUG]['power']); self.assertEqual(u['type'], 'Legend')

    def test_go_solo_still_attacks_this_turn(self):
        g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, 5); l = legend(g, p, self.SLUG)
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'go_solo')); drive(g)
        self.assertTrue(g.can_attack(g.unit(l['uid']), p, 'gigs'))

    def test_spent_legend_enters_spent(self):
        g, p, q = new(); eddies(g, p, 5); l = legend(g, p, self.SLUG, ready=False)
        g.apply(self.acts(g)[0]); drive(g)
        u = g.unit(l['uid']); self.assertFalse(u['ready']); self.assertTrue(u['lag'])

    def test_legend_spent_to_help_pay_for_itself_enters_spent(self):
        """Adam Smasher costs 9: 8 Eddies plus the Legend itself (FAQ: a Legend may be spent for an Eddie when playing it)."""
        g, p, q = new(); eddies(g, p, 8); l = legend(g, p, 'adam-smasher-ender-of-legends')
        self.assertEqual(len(self.acts(g)), 1); g.apply(self.acts(g)[0])
        while g.payment: g.apply({'action': 'pay', 'resource': l['uid']} if g.payment['remaining'] == 1 and l['ready'] else g.legal_actions()[0])
        g.advance(); u = g.unit(l['uid']); self.assertIsNotNone(u); self.assertFalse(u['ready']); self.assertTrue(u['lag'])

    def test_not_offered_when_unaffordable_facedown_or_cost_null(self):
        g, p, q = new(); eddies(g, p, 3); legend(g, p, self.SLUG); self.assertEqual(self.acts(g), [])       # 3 Eddies + the Legend itself = 4 < 5
        g, p, q = new(); eddies(g, p, 9); legend(g, p, self.SLUG, up=False); self.assertEqual(self.acts(g), [])       # CR 3.4.1: no card info
        g, p, q = new(); eddies(g, p, 9); legend(g, p, 'padre-man-of-the-cross'); self.assertEqual(self.acts(g), [])      # CR 4.5.3: Null cost

    def test_main_phase_only(self):
        g, p, q = new(); eddies(g, p, 5); legend(g, p, self.SLUG); a = field(g, q, 'rockn-rockerboy')
        g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
        self.assertEqual(self.acts(g), []); self.assertEqual(self.acts(g, 'go_solo'), [])

    def test_go_solo_modifiers_do_not_apply(self):
        """Riot Shield (+2 to use {Go Solo}), Nocturne OP55-N1 and solo_discount only change {Go Solo}."""
        g, p, q = new(); eddies(g, p, 8); l = legend(g, p, self.SLUG); equip(g, field(g, q, 'psycho-squad'), 'riot-shield')
        self.assertEqual(self.acts(g, 'go_solo')[0]['cost'], 7); self.assertEqual(self.acts(g)[0]['cost'], 5)
        g.add_mod('solo_discount', l['uid'], 2); self.assertEqual(self.acts(g, 'go_solo')[0]['cost'], 5); self.assertEqual(self.acts(g)[0]['cost'], 5)

    def test_riot_shield_makes_play_legend_the_only_affordable_way(self):
        g, p, q = new(); eddies(g, p, 5); legend(g, p, self.SLUG); equip(g, field(g, q, 'psycho-squad'), 'riot-shield')
        self.assertEqual(self.acts(g, 'go_solo'), []); self.assertEqual(len(self.acts(g)), 1)

    def test_play_effects_still_trigger(self):
        g, p, q = new(); eddies(g, p, 9); a = field(g, q, 'rockn-rockerboy'); l = legend(g, p, 'adam-smasher-ender-of-legends')
        g.apply(self.acts(g)[0]); drive(g, {'target': a['uid']}); self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(l['uid']))

    def test_leaving_the_field_removes_the_legend(self):
        g, p, q = new(); eddies(g, p, 5); l = legend(g, p, self.SLUG); g.apply(self.acts(g)[0]); drive(g)
        g.defeat(g.unit(l['uid']), p); drive(g); self.assertEqual(zone(g, l), 'removed')

    def test_ai_players_see_and_can_choose_it(self):
        from agents import GUIDE, HeuristicAgent, LLMAgent
        g, p, q = new(); eddies(g, p, 5); l = legend(g, p, self.SLUG); equip(g, field(g, q, 'psycho-squad'), 'riot-shield')
        actions = g.legal_actions(); obs = g.observe(p); self.assertIn('play_legend', GUIDE)
        idx = next(i for i, a in enumerate(actions) if a['action'] == 'play_legend')
        seen = []
        class Fake(LLMAgent):
            def complete(self, prompt): seen.append(prompt); return '{"action_id":"%d"}' % idx
        self.assertEqual(Fake().choose(obs, actions), idx); self.assertIn('play_legend', seen[0])
        # With Go Solo priced out, the offline agent prefers developing the Legend over ending the turn.
        self.assertEqual(actions[HeuristicAgent(0).choose(obs, actions)]['action'], 'play_legend')


if __name__ == '__main__':
    unittest.main()

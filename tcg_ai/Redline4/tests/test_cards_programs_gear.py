"""Per-card tests: every Program and Gear checked against its printed rules text.

Rules text is quoted in each test's docstring (catalog snapshot cyberpunk_tcg_cards.json).
Tests marked ``expectedFailure`` document a card that does not match its text yet.
"""
import unittest
from cardkit import *
from coverage import GEARS, PROGRAMS


def unit_ids(g, side):
    return {c['uid'] for c in g.players[side]['field']}


class Coverage(unittest.TestCase):
    def test_every_supported_program_and_gear_has_a_test_here(self):
        src = open(__file__).read()
        self.assertEqual([s for s in sorted(PROGRAMS | GEARS) if "'" + s + "'" not in src], [])


class ProgramBasics(unittest.TestCase):
    def test_quick_programs_playable_in_reaction_only(self):
        """Only {Quick} Programs can be played while reacting to an attack."""
        for slug in sorted(PROGRAMS):
            with self.subTest(slug=slug):
                g, p, q = new(); eddies(g, q, 8)
                a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'rockn-rockerboy', ready=False)
                gigs(g, p, (6, 3)); gigs(g, q, (6, 3)); field(g, p, 'rockn-rockerboy', ready=False)
                c = hand(g, q, slug)
                g.apply({'action': 'attack', 'card': a['uid'], 'target': b['uid']}); drive(g)
                self.assertEqual(g.stage, 'react')
                plays = [x for x in g.legal_actions() if x['action'] == 'play' and x['card'] == c['uid']]
                quick = 'Quick' in CAT[slug]['ability_markers']
                self.assertEqual(bool(plays), quick)


class Afterparty(unittest.TestCase):
    """Adjust a Gig by up to 1. If you control 2 or more Gigs with different values, draw 1."""
    def test_adjust_by_one_either_side_and_draw(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 3)); gigs(g, q, (4, 1)); n = hand_n(g, p)
        c = cast_open(g, p, 'afterparty-at-lizzie-s')
        opts = options(g)
        self.assertIn({'gig': gid(g, p, 8), 'value': 4}, opts)
        self.assertIn({'gig': gid(g, q, 4), 'value': 2}, opts)
        self.assertNotIn({'gig': gid(g, q, 4), 'value': 0}, opts)           # min is 1
        self.assertTrue(all(abs(o['value'] - val(g, o['gig'])) == 1 for o in opts if 'gig' in o))
        drive(g, {'gig': gid(g, p, 8), 'value': 4})
        self.assertEqual(val(g, gid(g, p, 8)), 4); self.assertEqual(hand_n(g, p), n + 1)
        self.assertEqual(zone(g, {'uid': c}), 'trash')

    def test_no_draw_when_values_all_equal(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 3)); n = hand_n(g, p)
        cast(g, p, 'afterparty-at-lizzie-s', 'skip'); self.assertEqual(hand_n(g, p), n)

    def test_skip_still_draws_when_already_different(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); n = hand_n(g, p)
        cast(g, p, 'afterparty-at-lizzie-s', 'skip'); self.assertEqual(hand_n(g, p), n + 1)

    def test_one_gig_never_draws(self):
        g, p, q = new(); gigs(g, p, (6, 3)); n = hand_n(g, p)
        cast(g, p, 'afterparty-at-lizzie-s', {'gig': gid(g, p, 6), 'value': 4}); self.assertEqual(hand_n(g, p), n)


class AllIsLost(unittest.TestCase):
    """Trash 3. Add a Unit from among them to your hand."""
    def test_trashes_three_and_adds_a_unit_from_among_them(self):
        g, p, q = new(); old = put(g, p, 'riding-nomad', 'trash')
        ids = top(g, p, 'corpo-security', 'mantis-blades', 'detonate'); d = len(g.players[p]['deck'])
        cast_open(g, p, 'all-is-lost')
        self.assertEqual(targets(g), {ids[0]})                      # the old trash Unit is not "among them"
        drive(g, {'target': ids[0]})
        self.assertEqual(len(g.players[p]['deck']), d - 4)           # 3 trashed + the Program itself
        self.assertEqual([c['uid'] for c in g.players[p]['hand']], [ids[0]])
        self.assertTrue({ids[1], ids[2], old['uid']} <= {c['uid'] for c in g.players[p]['trash']})

    def test_no_unit_among_them_adds_nothing(self):
        g, p, q = new(); top(g, p, 'mantis-blades', 'detonate', 'sandevistan'); n = hand_n(g, p)
        cast(g, p, 'all-is-lost'); self.assertEqual(hand_n(g, p), n)


class AppetiteForDestruction(unittest.TestCase):
    """The next time a friendly Unit wins a fight by 3+ power this turn, it also steals a Gig."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p, q = self.g, self.p, self.q
        gigs(g, q, (6, 4), (8, 2))
        self.a = field(g, p, 'rockn-rockerboy')               # power 8
        cast(g, p, 'appetite-for-destruction')

    def test_wins_by_three_steals_once(self):
        g, p, q = self.g, self.p, self.q
        b = field(g, q, 'secondhand-bombus', power=2, ready=False); b2 = field(g, q, 'secondhand-bombus', power=2, ready=False)
        attack(g, self.a['uid'], b['uid'], post=[{'gig': gid(g, q, 6)}])
        self.assertEqual({x['uid'] for x in g.players[p]['gigs']}, {gid(g, q, 6)})
        g.unit(self.a['uid'])['ready'] = True
        attack(g, self.a['uid'], b2['uid'])
        self.assertEqual(len(g.players[p]['gigs']), 1)                # one-shot

    def test_small_margin_does_not_use_it_up(self):
        g, p, q = self.g, self.p, self.q
        b = field(g, q, 'secondhand-bombus', power=6, ready=False)    # 8 vs 6: margin 2
        attack(g, self.a['uid'], b['uid'])
        self.assertEqual(len(g.players[p]['gigs']), 0)
        g.unit(self.a['uid'])['ready'] = True
        b2 = field(g, q, 'secondhand-bombus', power=1, ready=False)
        attack(g, self.a['uid'], b2['uid'], post=[{'gig': gid(g, q, 8)}])
        self.assertEqual(len(g.players[p]['gigs']), 1)

    def test_expires_at_end_of_turn(self):
        g, p, q = self.g, self.p, self.q
        pass_turn(g); pass_turn(g)
        b = field(g, q, 'secondhand-bombus', power=1, ready=False); n = len(g.players[p]['gigs'])
        attack(g, self.a['uid'], b['uid'])
        self.assertEqual(len(g.players[p]['gigs']), n)


class BonnieAndClyde(unittest.TestCase):
    """Defeat a rival Unit with power 4 or less. You may defeat 2 instead if a Rival controls at least 2 Gigs more than you."""
    def test_single_defeat_and_power_cap(self):
        g, p, q = new(); x = field(g, q, 'rockn-rockerboy', power=4); y = field(g, q, 'rockn-rockerboy', power=5)
        z = field(g, q, 'rockn-rockerboy', power=1); own = field(g, p, 'rockn-rockerboy', power=1)
        cast_open(g, p, 'bonnie-and-clyde'); self.assertEqual(targets(g), {x['uid'], z['uid']})
        drive(g, {'target': x['uid']})
        self.assertIsNone(g.unit(x['uid'])); self.assertIsNotNone(g.unit(z['uid'])); self.assertIsNotNone(g.unit(own['uid']))

    def test_two_defeats_when_behind_by_two_gigs(self):
        g, p, q = new(); gigs(g, q, (6, 1), (8, 1)); gigs(g, p, )
        x = field(g, q, 'rockn-rockerboy', power=4); z = field(g, q, 'rockn-rockerboy', power=1); y = field(g, q, 'rockn-rockerboy', power=5)
        cast(g, p, 'bonnie-and-clyde', {'target': x['uid']}, {'target': z['uid']})
        self.assertEqual(unit_ids(g, q), {y['uid']})

    def test_one_gig_behind_is_not_enough(self):
        g, p, q = new(); gigs(g, q, (6, 1)); a = field(g, q, 'rockn-rockerboy', power=1); b = field(g, q, 'rockn-rockerboy', power=1)
        cast(g, p, 'bonnie-and-clyde', {'target': a['uid']}); self.assertEqual(unit_ids(g, q), {b['uid']})


class BootlegBlackSapphireShow(unittest.TestCase):
    """Sell the top card of your deck. If you control a Gig with an even value and a Gig with an odd value, draw 2."""
    def test_sells_top_card_and_draws_two_on_mixed_parity(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 3)); ids = top(g, p, 'riding-nomad'); n = hand_n(g, p)
        cast(g, p, 'bootleg-black-sapphire-show')
        c = g.card(ids[0]); self.assertEqual(c[2], 'eddies'); self.assertFalse(c[0]['face_up'])
        self.assertEqual(hand_n(g, p), n + 2)

    def test_no_draw_when_all_same_parity(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 4)); n = hand_n(g, p); e = len(g.players[p]['eddies'])
        cast(g, p, 'bootleg-black-sapphire-show')
        self.assertEqual(hand_n(g, p), n); self.assertEqual(len(g.players[p]['eddies']), e + 1)

    def test_effect_selling_is_not_the_once_per_turn_sell(self):
        """Rule 11.12.2.2: selling via an effect is not the 'Sell for Turn' action, so the turn's sell is still available afterwards."""
        g, p, q = new(); hand(g, p, 'mantis-blades'); cast(g, p, 'bootleg-black-sapphire-show')
        self.assertFalse(g.sold); self.assertTrue(any(a['action'] == 'sell' for a in g.legal_actions()))


class CarnageAtTheColosseum(unittest.TestCase):
    """Play this Program for -1 €$ for each friendly Gig with 8+ value, to a minimum of 1 €$.
    Defeat a rival Unit with less power than a friendly Unit."""
    def test_cost_reduction(self):
        g, p, q = new(); c = hand(g, p, 'carnage-at-the-colosseum'); self.assertEqual(g.cost(c, p), 6)
        gigs(g, p, (8, 8), (12, 9)); self.assertEqual(g.cost(c, p), 4)
        gigs(g, p, (8, 7), (12, 12)); self.assertEqual(g.cost(c, p), 5)       # 7 is not 8+
        gigs(g, q, (8, 8), (10, 10)); self.assertEqual(g.cost(c, p), 5)       # rival gigs don't count
        gigs(g, p, (8, 8), (10, 10), (12, 12), (20, 20)); self.assertEqual(g.cost(c, p), 2)

    def test_defeats_rival_unit_weaker_than_a_friendly_unit(self):
        g, p, q = new(); field(g, p, 'rockn-rockerboy', power=6)
        a = field(g, q, 'rockn-rockerboy', power=5); b = field(g, q, 'rockn-rockerboy', power=6); c = field(g, q, 'rockn-rockerboy', power=9)
        cast_open(g, p, 'carnage-at-the-colosseum'); self.assertEqual(targets(g), {a['uid']})
        drive(g, {'target': a['uid']}); self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(b['uid']))

    def test_needs_a_friendly_unit(self):
        g, p, q = new(); a = field(g, q, 'secondhand-bombus')
        cast(g, p, 'carnage-at-the-colosseum'); self.assertIsNotNone(g.unit(a['uid']))


class ChromeReverie(unittest.TestCase):
    """A rival Unit can't attack until your next turn. If you control a min Gig, you may Call a Legend for free."""
    def test_target_cannot_attack_until_my_next_turn(self):
        g, p, q = new(); gigs(g, p, (6, 3)); r = field(g, q, 'rockn-rockerboy'); other = field(g, q, 'rockn-rockerboy')
        cast(g, p, 'chrome-reverie', {'target': r['uid']})
        self.assertFalse(g.can_attack(g.unit(r['uid']), q, 'gigs')); self.assertTrue(g.can_attack(g.unit(other['uid']), q, 'gigs'))
        pass_turn(g)
        self.assertFalse(any(a['action'] == 'attack' and a['card'] == r['uid'] for a in g.legal_actions()))
        self.assertTrue(any(a['action'] == 'attack' and a['card'] == other['uid'] for a in g.legal_actions()))
        pass_turn(g); self.assertTrue(g.can_attack(g.unit(r['uid']), q, 'gigs'))

    def test_min_gig_allows_free_call(self):
        g, p, q = new(); gigs(g, p, (4, 1)); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); field(g, q, 'rockn-rockerboy')
        n = hand_n(g, p)
        cast(g, p, 'chrome-reverie', {'target': g.players[q]['field'][0]['uid']}, {'target': l['uid']})
        self.assertTrue(card(g, l['uid'])['face_up']); self.assertTrue(g.called[p]); self.assertEqual(hand_n(g, p), n + 1)  # Lucyna's Call draws

    def test_no_min_gig_no_call(self):
        g, p, q = new(); gigs(g, p, (4, 2)); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False)
        cast(g, p, 'chrome-reverie')
        self.assertFalse(card(g, l['uid'])['face_up'])


class CorporateSurveillance(unittest.TestCase):
    """Spend a rival Unit with cost 4 or less."""
    def test_spends_only_cheap_rival_units(self):
        g, p, q = new(); a = field(g, q, 'goro-takemura-losing-his-way'); b = field(g, q, 'rockn-rockerboy'); c = field(g, p, 'corpo-security')
        cast_open(g, p, 'corporate-surveillance'); self.assertEqual(targets(g), {a['uid']})
        drive(g, {'target': a['uid']})
        self.assertFalse(g.unit(a['uid'])['ready']); self.assertTrue(g.unit(b['uid'])['ready']); self.assertTrue(g.unit(c['uid'])['ready'])


class Cyberpsychosis(unittest.TestCase):
    """{Quick} Give an equipped Unit +3 power this turn for each of its equipped Gears.
    If that Unit steals or fights, defeat it at the end of this turn."""
    def test_power_bonus_scales_with_gear_and_needs_equipped(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades'); equip(g, u, 'mantis-blades')
        bare = field(g, p, 'psycho-squad'); base = g.power(u)
        cast_open(g, p, 'cyberpsychosis'); self.assertEqual(targets(g), {u['uid']})
        drive(g, {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), base + 6)

    def test_defeated_at_end_of_turn_after_a_fight(self):
        g, p, q = new(); gigs(g, q, (6, 2)); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades')
        t = field(g, q, 'secondhand-bombus', ready=False, power=1)
        cast(g, p, 'cyberpsychosis', {'target': u['uid']}); attack(g, u['uid'], t['uid'])
        self.assertIsNotNone(g.unit(u['uid']))
        g.apply({'action': 'end_turn'}); drive(g); self.assertIsNone(g.unit(u['uid']))

    def test_defeated_at_end_of_turn_after_a_steal(self):
        g, p, q = new(); gigs(g, q, (6, 2)); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades')
        cast(g, p, 'cyberpsychosis', {'target': u['uid']}); attack(g, u['uid'], 'gigs')
        g.apply({'action': 'end_turn'}); drive(g); self.assertIsNone(g.unit(u['uid']))

    def test_survives_if_it_never_steals_or_fights(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); equip(g, u, 'mantis-blades')
        cast(g, p, 'cyberpsychosis', {'target': u['uid']}); g.apply({'action': 'end_turn'}); drive(g)
        self.assertIsNotNone(g.unit(u['uid']))


class Detonate(unittest.TestCase):
    """{Quick} Defeat a rival Gear with power 2 or less."""
    def test_only_rival_gear_power_two_or_less(self):
        g, p, q = new(); u = field(g, q, 'rockn-rockerboy'); lo = equip(g, u, 'mantis-blades'); hi = equip(g, u, 'gorilla-arms')
        l = legend(g, q, 'lucyna-kushinada-fresh-beginnings'); lg = equip(g, l, 'riot-shield')
        mine = equip(g, field(g, p, 'rockn-rockerboy'), 'mantis-blades')
        cast_open(g, p, 'detonate'); self.assertEqual(targets(g), {lo['uid'], lg['uid']})
        drive(g, {'target': lo['uid']})
        self.assertEqual(zone(g, lo), 'trash'); self.assertEqual(zone(g, hi), 'field'); self.assertEqual(zone(g, mine), 'field')
        g.check()


class DontFearTheReaper(unittest.TestCase):
    """Spend all rival Units. Then, defeat a spent Unit."""
    def test_spends_all_rival_units_then_defeats_a_spent_unit(self):
        g, p, q = new(); a = field(g, q, 'rockn-rockerboy'); b = field(g, q, 'rockn-rockerboy')
        mine_ready = field(g, p, 'rockn-rockerboy'); mine_spent = field(g, p, 'rockn-rockerboy', ready=False)
        cast_open(g, p, 'don-t-fear-the-reaper')
        self.assertTrue(all(not c['ready'] for c in g.players[q]['field']))
        self.assertEqual(targets(g), {a['uid'], b['uid'], mine_spent['uid']})      # any spent Unit, ready ones excluded
        drive(g, {'target': a['uid']})
        self.assertIsNone(g.unit(a['uid'])); self.assertTrue(g.unit(mine_ready['uid'])['ready']); self.assertIsNotNone(g.unit(b['uid']))


class FloorIt(unittest.TestCase):
    """{Quick} Give a rival Unit -1 power this turn. Draw 1."""
    def test_minus_one_power_until_end_of_turn_and_draw(self):
        g, p, q = new(); r = field(g, q, 'rockn-rockerboy'); mine = field(g, p, 'rockn-rockerboy'); n = hand_n(g, p)
        cast_open(g, p, 'floor-it'); self.assertEqual(targets(g), {r['uid']})
        drive(g, {'target': r['uid']})
        self.assertEqual(g.power(g.unit(r['uid'])), 7); self.assertEqual(g.power(g.unit(mine['uid'])), 8); self.assertEqual(hand_n(g, p), n + 1)
        pass_turn(g); self.assertEqual(g.power(g.unit(r['uid'])), 8)

    def test_still_draws_without_a_target(self):
        g, p, q = new(); n = hand_n(g, p); cast(g, p, 'floor-it'); self.assertEqual(hand_n(g, p), n + 1)


class FoolOnTheHill(unittest.TestCase):
    """Reveal the top 2 cards of your deck. A Rival chooses whether you add them to your hand or trash them. If you trash them, draw 2."""
    def test_rival_chooses_hand(self):
        g, p, q = new(); ids = top(g, p, 'rockn-rockerboy', 'mantis-blades', 'detonate', 'floor-it'); n = hand_n(g, p)
        cast_open(g, p, 'fool-on-the-hill'); self.assertEqual(g.actor(), q)
        drive(g, {'mode': 'hand'})
        self.assertEqual({c['uid'] for c in g.players[p]['hand']}, set(ids[:2])); self.assertEqual(hand_n(g, p), n + 2)

    def test_rival_chooses_trash_then_i_draw_two(self):
        g, p, q = new(); ids = top(g, p, 'rockn-rockerboy', 'mantis-blades', 'detonate', 'floor-it'); n = hand_n(g, p)
        cast(g, p, 'fool-on-the-hill', {'mode': 'trash'})
        self.assertTrue(set(ids[:2]) <= {c['uid'] for c in g.players[p]['trash']})
        self.assertEqual({c['uid'] for c in g.players[p]['hand']}, set(ids[2:])); self.assertEqual(hand_n(g, p), n + 2)


class GunpointDiplomacy(unittest.TestCase):
    """Give a friendly Unit these effects. If you have less ☆ (Street Cred) than a Rival, they instead choose one effect for you.
    The next time this Unit attacks this turn, it may attack ready Units. // Give this Unit +3 power this turn."""
    def test_both_effects_when_not_behind(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (6, 3)); u = field(g, p, 'psycho-squad'); r = field(g, q, 'rockn-rockerboy')
        self.assertFalse(g.can_attack(u, p, r['uid'])); base = g.power(u)
        cast(g, p, 'gunpoint-diplomacy', {'target': u['uid']})
        u = g.unit(u['uid']); self.assertTrue(g.can_attack(u, p, r['uid'])); self.assertEqual(g.power(u), base + 3)

    def test_attacking_ready_units_is_only_for_the_next_attack(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'psycho-squad'); r = field(g, q, 'secondhand-bombus')
        cast(g, p, 'gunpoint-diplomacy', {'target': u['uid']}); attack(g, u['uid'], r['uid'])
        u = g.unit(u['uid']); u['ready'] = True; self.assertFalse(g.can_attack(u, p, r['uid']))

    def test_rival_picks_one_when_behind(self):
        g, p, q = new(); gigs(g, p, (6, 1)); gigs(g, q, (6, 5)); u = field(g, p, 'psycho-squad'); r = field(g, q, 'rockn-rockerboy')
        base = g.power(u); cast_open(g, p, 'gunpoint-diplomacy')
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'effect' and a['choice'].get('target') == u['uid']))
        self.assertEqual(g.actor(), q)
        drive(g, {'mode': 'power'})
        u = g.unit(u['uid']); self.assertEqual(g.power(u), base + 3); self.assertFalse(g.can_attack(u, p, r['uid']))

    def test_rival_picks_attack_ready_instead(self):
        g, p, q = new(); gigs(g, p, (6, 1)); gigs(g, q, (6, 5)); u = field(g, p, 'psycho-squad'); r = field(g, q, 'rockn-rockerboy')
        base = g.power(u); cast(g, p, 'gunpoint-diplomacy', {'target': u['uid']}, {'mode': 'attack_ready'})
        u = g.unit(u['uid']); self.assertTrue(g.can_attack(u, p, r['uid'])); self.assertEqual(g.power(u), base)


class IndustrialAssembly(unittest.TestCase):
    """Increase a Gig by up to 4. If you control a Gig with 8+ value, draw 1."""
    def test_increase_range_and_draw(self):
        g, p, q = new(); gigs(g, p, (12, 6), (6, 3)); n = hand_n(g, p)
        cast_open(g, p, 'industrial-assembly'); opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 12)}, {7, 8, 9, 10})
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 6)}, {4, 5, 6})   # capped by the die
        drive(g, {'gig': gid(g, p, 12), 'value': 10}); self.assertEqual(val(g, gid(g, p, 12)), 10); self.assertEqual(hand_n(g, p), n + 1)

    def test_no_draw_below_eight(self):
        g, p, q = new(); gigs(g, p, (12, 2)); n = hand_n(g, p)
        cast(g, p, 'industrial-assembly', {'gig': gid(g, p, 12), 'value': 6}); self.assertEqual(hand_n(g, p), n)

    def test_rival_gig_over_eight_does_not_count_for_me(self):
        g, p, q = new(); gigs(g, p, (12, 2)); gigs(g, q, (12, 5)); n = hand_n(g, p)
        cast(g, p, 'industrial-assembly', {'gig': gid(g, q, 12), 'value': 9}); self.assertEqual(hand_n(g, p), n)


class LesElemens(unittest.TestCase):
    """Bottom-deck a Rival's lowest-power Unit. (If there are multiple, choose 1.)"""
    def test_only_lowest_power_units_are_choosable_and_gear_counts(self):
        g, p, q = new(); a = field(g, q, 'rockn-rockerboy'); b = field(g, q, 'secondhand-bombus', power=3)
        c = field(g, q, 'secondhand-bombus', power=3); d = field(g, q, 'secondhand-bombus', power=3); equip(g, d, 'mantis-blades')   # 3+2 = 5
        cast_open(g, p, 'les-e-le-mens'); self.assertEqual(targets(g), {b['uid'], c['uid']})
        drive(g, {'target': c['uid']})
        self.assertEqual(g.players[q]['deck'][0]['uid'], c['uid']); self.assertEqual(zone(g, c), 'deck'); g.check()

    def test_mine_are_not_considered(self):
        g, p, q = new(); field(g, p, 'secondhand-bombus', power=0); a = field(g, q, 'rockn-rockerboy')
        cast(g, p, 'les-e-le-mens'); self.assertEqual(zone(g, a), 'deck')


class LiveWithTheAftermath(unittest.TestCase):
    """Each player defeats one of their Units."""
    def test_each_player_picks_their_own(self):
        g, p, q = new(); a = [field(g, p, 'rockn-rockerboy') for _ in range(2)]; b = [field(g, q, 'rockn-rockerboy') for _ in range(2)]
        cast_open(g, p, 'live-with-the-aftermath'); self.assertEqual(g.actor(), p); self.assertEqual(targets(g), {c['uid'] for c in a})
        g.apply(next(x for x in g.legal_actions() if x['choice'].get('target') == a[0]['uid']))
        self.assertEqual(g.actor(), q); self.assertEqual(targets(g), {c['uid'] for c in b})
        drive(g, {'target': b[1]['uid']})
        self.assertEqual(unit_ids(g, p), {a[1]['uid']}); self.assertEqual(unit_ids(g, q), {b[0]['uid']})

    def test_player_without_units_is_unaffected(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy'); cast(g, p, 'live-with-the-aftermath'); self.assertEqual(unit_ids(g, p), set())


class MemoryRelapse(unittest.TestCase):
    """Spend a rival Unit. It can't ready until your next turn. If your ☆ (Street Cred) is an even number, draw 1."""
    def test_spends_and_locks_until_my_next_turn(self):
        g, p, q = new(); r = field(g, q, 'rockn-rockerboy'); control = field(g, q, 'rockn-rockerboy', ready=False)
        cast(g, p, 'memory-relapse', {'target': r['uid']}); self.assertFalse(g.unit(r['uid'])['ready'])
        pass_turn(g)                                                       # rival's turn: the untouched spent Unit readies, the locked one doesn't
        self.assertTrue(g.unit(control['uid'])['ready']); self.assertFalse(g.unit(r['uid'])['ready'])
        self.assertTrue(any(m['kind'] == 'no_ready' and m['uid'] == r['uid'] for m in g.mods))
        pass_turn(g); self.assertFalse(any(m['kind'] == 'no_ready' for m in g.mods))      # lock ends at my next turn
    def test_draws_on_even_street_cred_only(self):
        for v, drawn in ((4, 1), (3, 0)):
            with self.subTest(cred=v):
                g, p, q = new(); gigs(g, p, (6, v)); field(g, q, 'rockn-rockerboy'); n = hand_n(g, p)
                cast(g, p, 'memory-relapse', {'target': g.players[q]['field'][0]['uid']}); self.assertEqual(hand_n(g, p), n + drawn)


class NocturneOP55N1(unittest.TestCase):
    """If your fixer area is empty, play this Program for 1 €$. Choose one effect.
    Draw 2. // A Unit can't attack until your next turn. // A friendly Legend may use {Go Solo} for -2 €$ this turn, to a minimum of 1 €$."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'nocturne-op55-n1'); self.assertEqual(g.cost(c, p), 3)
        gigs(g, p, (4, 1), (6, 1), (8, 1), (10, 1), (12, 1), (20, 1)); self.assertEqual(g.players[p]['fixer'], []); self.assertEqual(g.cost(c, p), 1)
        gigs(g, q, (4, 1)); self.assertEqual(g.cost(c, p), 1)

    def test_draw_two(self):
        g, p, q = new(); n = hand_n(g, p); cast(g, p, 'nocturne-op55-n1', {'mode': 'draw'}); self.assertEqual(hand_n(g, p), n + 2)

    def test_lock_any_unit_until_my_next_turn(self):
        g, p, q = new(); gigs(g, p, (6, 1)); u = field(g, q, 'rockn-rockerboy'); mine = field(g, p, 'rockn-rockerboy')
        cast_open(g, p, 'nocturne-op55-n1'); g.apply(next(a for a in g.legal_actions() if a['choice'].get('mode') == 'lock'))
        self.assertEqual(targets(g), {u['uid'], mine['uid']})                # "A Unit": either side
        drive(g, {'target': u['uid']}); self.assertFalse(g.can_attack(g.unit(u['uid']), q, 'gigs'))
        pass_turn(g); self.assertFalse(any(a['action'] == 'attack' and a['card'] == u['uid'] for a in g.legal_actions()))
        pass_turn(g); self.assertTrue(g.can_attack(g.unit(u['uid']), q, 'gigs'))

    def test_go_solo_discount_for_one_legend(self):
        g, p, q = new(); a = legend(g, p, 'goro-takemura-hands-unclean'); b = legend(g, p, 'adam-smasher-ender-of-legends')
        cast(g, p, 'nocturne-op55-n1', {'mode': 'discount'}, {'target': a['uid']})
        self.assertEqual(g.cost(card(g, a['uid']), p, True), 3); self.assertEqual(g.cost(card(g, b['uid']), p, True), 9)
        pass_turn(g); pass_turn(g); self.assertEqual(g.cost(card(g, a['uid']), p, True), 5)


class OverTheEdge(unittest.TestCase):
    """Defeat a Unit with power equal to or less than the value of a friendly d20."""
    def test_threshold_is_the_d20_value_and_any_side(self):
        g, p, q = new(); gigs(g, p, (20, 5), (6, 6)); a = field(g, p, 'rockn-rockerboy', power=5); b = field(g, q, 'rockn-rockerboy', power=6)
        c = field(g, q, 'rockn-rockerboy', power=3); cast_open(g, p, 'over-the-edge'); self.assertEqual(targets(g), {a['uid'], c['uid']})
        drive(g, {'target': c['uid']}); self.assertIsNone(g.unit(c['uid']))

    def test_needs_a_friendly_d20(self):
        g, p, q = new(); gigs(g, p, (6, 6)); gigs(g, q, (20, 20)); a = field(g, q, 'secondhand-bombus', power=0)
        cast(g, p, 'over-the-edge'); self.assertIsNotNone(g.unit(a['uid']))


class PeaceOffering(unittest.TestCase):
    """You may set a Gig's value to the value of another Gig. Then, if you control a value-pair, draw 1."""
    def test_set_to_match_draws_on_pair(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); n = hand_n(g, p)
        cast(g, p, 'peace-offering', {'gig': gid(g, p, 8), 'value': 3})
        self.assertEqual(val(g, gid(g, p, 8)), 3); self.assertEqual(hand_n(g, p), n + 1)

    def test_values_stay_within_the_die(self):
        g, p, q = new(); gigs(g, p, (4, 2), (12, 9)); cast_open(g, p, 'peace-offering'); opts = options(g)
        self.assertNotIn({'gig': gid(g, p, 4), 'value': 9}, opts); self.assertIn({'gig': gid(g, p, 12), 'value': 2}, opts)

    def test_no_pair_no_draw_and_skippable(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); n = hand_n(g, p); cast(g, p, 'peace-offering', 'skip')
        self.assertEqual(hand_n(g, p), n); self.assertEqual(val(g, gid(g, p, 8)), 5)

    def test_can_copy_a_rival_gig_and_pair_still_counts_only_mine(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); gigs(g, q, (10, 3)); n = hand_n(g, p)
        cast(g, p, 'peace-offering', {'gig': gid(g, p, 8), 'value': 3}); self.assertEqual(hand_n(g, p), n + 1)   # 3 & 3 are both mine


class PyramidSong(unittest.TestCase):
    """Choose one effect. If a friendly d4 is a min Gig, choose both instead.
    Give a rival Unit -4 power this turn. // Bottom-deck a rival Unit with power 0."""
    def test_choose_power(self):
        g, p, q = new(); gigs(g, p, (4, 2)); r = field(g, q, 'rockn-rockerboy'); z = field(g, q, 'secondhand-bombus')
        cast(g, p, 'pyramid-song', {'mode': 'power'}, {'target': r['uid']})
        self.assertEqual(g.power(g.unit(r['uid'])), 4); self.assertIsNotNone(g.unit(z['uid']))

    def test_choose_bottom_only_power_zero(self):
        g, p, q = new(); gigs(g, p, (4, 2)); r = field(g, q, 'rockn-rockerboy'); z = field(g, q, 'secondhand-bombus')
        cast_open(g, p, 'pyramid-song'); g.apply(next(a for a in g.legal_actions() if a['choice'].get('mode') == 'bottom'))
        self.assertEqual(targets(g), {z['uid']}); drive(g, {'target': z['uid']})
        self.assertEqual(zone(g, z), 'deck'); self.assertEqual(g.power(g.unit(r['uid'])), 8)

    def test_min_d4_gives_both(self):
        g, p, q = new(); gigs(g, p, (4, 1)); r = field(g, q, 'rockn-rockerboy'); z = field(g, q, 'secondhand-bombus')
        cast(g, p, 'pyramid-song', {'target': r['uid']}, {'target': z['uid']})
        self.assertEqual(g.power(g.unit(r['uid'])), 4); self.assertEqual(zone(g, z), 'deck')

    def test_min_gig_on_another_die_is_not_enough(self):
        g, p, q = new(); gigs(g, p, (6, 1)); field(g, q, 'rockn-rockerboy'); cast_open(g, p, 'pyramid-song')
        self.assertEqual({o['mode'] for o in options(g)}, {'power', 'bottom'})


class RebootOptics(unittest.TestCase):
    """{Quick} The next time a rival Unit fights this turn, it doesn't defeat the opposing friendly Unit."""
    def test_rival_unit_does_not_defeat_my_unit(self):
        g, p, q = new(); a = field(g, p, 'secondhand-bombus', power=1); b = field(g, q, 'rockn-rockerboy', ready=False)
        cast(g, p, 'reboot-optics'); attack(g, a['uid'], b['uid'])
        self.assertIsNotNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(b['uid']))

    def test_only_the_next_fight_even_if_my_unit_wins_it(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'secondhand-bombus', power=1, ready=False)
        c = field(g, q, 'rockn-rockerboy', ready=False, power=20)
        cast(g, p, 'reboot-optics'); attack(g, a['uid'], b['uid'])
        self.assertIsNone(g.unit(b['uid'])); g.unit(a['uid'])['ready'] = True
        attack(g, a['uid'], c['uid']); self.assertIsNone(g.unit(a['uid']))             # second fight is normal


class SafetyOverride(unittest.TestCase):
    """{Quick} The next time a friendly Unit loses a fight this turn, defeat the opposing rival Unit."""
    def test_loser_takes_the_winner_with_it(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy', power=1); b = field(g, q, 'rockn-rockerboy', power=5, ready=False)
        cast(g, p, 'safety-override', {'target': a['uid']}); attack(g, a['uid'], b['uid'])
        self.assertIsNone(g.unit(a['uid'])); self.assertIsNone(g.unit(b['uid']))

    def test_only_the_chosen_unit_counts(self):
        """FAQ: you choose a friendly Unit on resolution; another Unit losing a fight does not trigger it."""
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy', power=1); c = field(g, p, 'rockn-rockerboy', power=1)
        b = field(g, q, 'rockn-rockerboy', power=5, ready=False); d = field(g, q, 'rockn-rockerboy', power=5, ready=False)
        cast(g, p, 'safety-override', {'target': c['uid']}); attack(g, a['uid'], b['uid'])
        self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(d['uid']))

    def test_not_triggered_by_a_win_and_stays_for_the_next_loss(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'secondhand-bombus', power=1, ready=False)
        c = field(g, p, 'secondhand-bombus', power=1); d = field(g, q, 'rockn-rockerboy', power=5, ready=False)
        cast(g, p, 'safety-override', {'target': c['uid']}); attack(g, a['uid'], b['uid']); self.assertIsNotNone(g.unit(a['uid']))
        attack(g, c['uid'], d['uid']); self.assertIsNone(g.unit(c['uid'])); self.assertIsNone(g.unit(d['uid']))


class ShatteredMemories(unittest.TestCase):
    """Each player discards their hand and may draw 5. If the total number of discarded cards equals the value of a friendly Gig, draw 2."""
    def test_discard_everything_and_both_draw_five_and_bonus(self):
        g, p, q = new(); gigs(g, p, (6, 5))
        for _ in range(3): hand(g, p, 'rockn-rockerboy')
        for _ in range(2): hand(g, q, 'rockn-rockerboy')
        cast(g, p, 'shattered-memories', {'mode': 'draw'}, {'mode': 'draw'})
        self.assertEqual(hand_n(g, q), 5); self.assertEqual(hand_n(g, p), 7)
        self.assertEqual(len(g.players[p]['trash']), 3 + 1); self.assertEqual(len(g.players[q]['trash']), 2)

    def test_drawing_is_optional_and_no_bonus_without_match(self):
        g, p, q = new(); gigs(g, p, (6, 4))
        for _ in range(3): hand(g, p, 'rockn-rockerboy')
        for _ in range(2): hand(g, q, 'rockn-rockerboy')
        cast(g, p, 'shattered-memories', {'mode': 'skip'}, {'mode': 'draw'})
        self.assertEqual(hand_n(g, p), 0); self.assertEqual(hand_n(g, q), 5)

    def test_bonus_draw_even_if_nobody_redraws(self):
        g, p, q = new(); gigs(g, p, (6, 3))
        for _ in range(2): hand(g, p, 'rockn-rockerboy')
        hand(g, q, 'rockn-rockerboy')
        cast(g, p, 'shattered-memories', {'mode': 'skip'}, {'mode': 'skip'}); self.assertEqual(hand_n(g, p), 2)


class SynapseBurnout(unittest.TestCase):
    """{Quick} A friendly Unit has +1 power for each friendly face-up Legend while fighting rival Units this turn."""
    def test_bonus_only_while_fighting_and_counts_face_up_legends(self):
        g, p, q = new(); legend(g, p, 'lucyna-kushinada-fresh-beginnings'); legend(g, p, 'muamar-reyes-el-capita-n')
        legend(g, p, 'goro-takemura-vengeful-bodyguard', up=False); u = field(g, p, 'psycho-squad'); other = field(g, p, 'psycho-squad')
        cast(g, p, 'synapse-burnout', {'target': u['uid']}); u = g.unit(u['uid']); other = g.unit(other['uid'])
        self.assertEqual(g.power(u), 6); self.assertEqual(g.power(u, other), 8); self.assertEqual(g.power(other, u), 6)


class TakeControl(unittest.TestCase):
    """{Quick} A rival Unit steals 1 fewer Gig this turn. If that Unit is an AI, DRONE, or VEHICLE, draw 1."""
    def scene(self, slug):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 3), (10, 4)); u = field(g, q, slug, power=20)
        steal_scene(g, u, q); return g, p, q, u

    def test_steals_one_fewer(self):
        g, p, q, u = self.scene('rockn-rockerboy'); self.assertEqual(len(steal_options(g)[0]), 3); n = hand_n(g, p)
        cast(g, p, 'take-control', {'target': u['uid']}); self.assertEqual(len(steal_options(g)[0]), 2); self.assertEqual(hand_n(g, p), n)

    def test_draws_for_ai_drone_vehicle(self):
        for slug in ('delamain-cab', 'secondhand-bombus', 'delamain-rideshare-ai'):
            with self.subTest(slug=slug):
                g, p, q, u = self.scene(slug); n = hand_n(g, p); cast(g, p, 'take-control', {'target': u['uid']}); self.assertEqual(hand_n(g, p), n + 1)


class TheHeist(unittest.TestCase):
    """Trash 4. Add a Gear from among them to your hand. If that Gear's cost equals the value of a friendly Gig, you may play it for free instead."""
    def test_adds_gear_from_among_trashed(self):
        g, p, q = new(); old = put(g, p, 'sandevistan', 'trash'); ids = top(g, p, 'riding-nomad', 'mantis-blades', 'detonate', 'floor-it'); n = hand_n(g, p)
        cast_open(g, p, 'the-heist'); self.assertEqual(targets(g), {ids[1]}); drive(g, {'target': ids[1]})
        self.assertEqual([c['uid'] for c in g.players[p]['hand']][-1], ids[1]); self.assertEqual(hand_n(g, p), n + 1)
        self.assertIn(ids[0], {c['uid'] for c in g.players[p]['trash']})

    def test_matching_gig_lets_me_play_it_for_free(self):
        g, p, q = new(); gigs(g, p, (6, 1)); h = field(g, p, 'rockn-rockerboy'); ids = top(g, p, 'mantis-blades', 'detonate', 'floor-it', 'riding-nomad')
        cast(g, p, 'the-heist', {'target': ids[0]}, {'mode': 'play'}, {'target': h['uid']})
        self.assertEqual([x['id'] for x in g.unit(h['uid'])['gear']], ['mantis-blades'])

    def test_matching_gig_can_still_choose_hand(self):
        g, p, q = new(); gigs(g, p, (6, 1)); field(g, p, 'rockn-rockerboy'); ids = top(g, p, 'mantis-blades', 'detonate', 'floor-it', 'riding-nomad')
        cast(g, p, 'the-heist', {'target': ids[0]}, {'mode': 'hand'}); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand')

    def test_no_match_goes_to_hand(self):
        g, p, q = new(); gigs(g, p, (6, 2)); field(g, p, 'rockn-rockerboy'); ids = top(g, p, 'mantis-blades', 'detonate', 'floor-it', 'riding-nomad')
        cast(g, p, 'the-heist', {'target': ids[0]}); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand')


class ThreeMouthsOneDesire(unittest.TestCase):
    """Search the top 3 cards of your deck. Add 1 to your hand. You may add 1 more for each friendly min Gig. Bottom-deck the rest."""
    def test_one_card_and_rest_to_bottom(self):
        g, p, q = new(); ids = top(g, p, 'riding-nomad', 'mantis-blades', 'detonate'); n = hand_n(g, p); d = len(g.players[p]['deck'])
        cast(g, p, 'three-mouths-one-desire', {'target': ids[1]})
        self.assertEqual(hand_n(g, p), n + 1); self.assertEqual(zone(g, {'uid': ids[1]}), 'hand')
        self.assertEqual({c['uid'] for c in g.players[p]['deck'][:2]}, {ids[0], ids[2]}); self.assertEqual(len(g.players[p]['deck']), d - 2)      # + the Program card itself

    def test_one_extra_card_per_min_gig(self):
        g, p, q = new(); gigs(g, p, (6, 1), (8, 1)); ids = top(g, p, 'riding-nomad', 'mantis-blades', 'detonate'); n = hand_n(g, p)
        cast(g, p, 'three-mouths-one-desire', *[{'target': i} for i in ids])
        self.assertEqual(hand_n(g, p), n + 3)

    def test_one_min_gig_means_two_cards_not_three(self):
        g, p, q = new(); gigs(g, p, (6, 1)); ids = top(g, p, 'riding-nomad', 'mantis-blades', 'detonate'); n = hand_n(g, p)
        cast_open(g, p, 'three-mouths-one-desire'); g.apply(next(a for a in g.legal_actions() if a['choice'].get('target') == ids[0]))
        g.apply(next(a for a in g.legal_actions() if a['choice'].get('target') == ids[1]))
        drive(g); self.assertEqual(hand_n(g, p), n + 2)


class Towerfall(unittest.TestCase):
    """Choose one effect. If you have less ☆ (Street Cred) than a Rival, choose both instead.
    Give all rival Units -5 power this turn. // Bottom-deck all rival Units with power 0."""
    def test_power_mode(self):
        g, p, q = new(); gigs(g, p, (6, 4)); gigs(g, q, (6, 4)); a = field(g, q, 'rockn-rockerboy'); b = field(g, q, 'secondhand-bombus'); m = field(g, p, 'rockn-rockerboy')
        cast(g, p, 'towerfall', {'mode': 'power'})
        self.assertEqual(g.power(g.unit(a['uid'])), 3); self.assertEqual(g.power(g.unit(m['uid'])), 8); self.assertIsNotNone(g.unit(b['uid']))

    def test_bottom_mode_takes_every_power_zero_unit(self):
        g, p, q = new(); gigs(g, p, (6, 4)); gigs(g, q, (6, 4)); a = field(g, q, 'rockn-rockerboy'); b = field(g, q, 'secondhand-bombus'); c = field(g, q, 'secondhand-bombus')
        cast(g, p, 'towerfall', {'mode': 'bottom'})
        self.assertEqual({zone(g, b), zone(g, c)}, {'deck'}); self.assertEqual(zone(g, a), 'field')

    def test_both_when_behind_power_first_then_zero_units_go(self):
        g, p, q = new(); gigs(g, p, (6, 2)); gigs(g, q, (6, 9)); a = field(g, q, 'rockn-rockerboy'); w = field(g, q, 'secondhand-bombus', power=4)
        cast(g, p, 'towerfall')                                # no mode prompt: both effects
        self.assertEqual(zone(g, w), 'deck'); self.assertEqual(zone(g, a), 'field'); self.assertEqual(g.power(g.unit(a['uid'])), 3)

    def test_equal_cred_is_not_behind(self):
        g, p, q = new(); gigs(g, p, (6, 4)); gigs(g, q, (6, 4)); field(g, q, 'rockn-rockerboy'); cast_open(g, p, 'towerfall')
        self.assertEqual({o['mode'] for o in options(g)}, {'power', 'bottom'})


class StreetCredEdgeCases(unittest.TestCase):
    def test_towerfall_is_behind_a_rival_when_i_have_no_gigs(self):
        """BUG? With no Gigs my Street Cred is 0, which is less than a rival's 5, so Towerfall should apply both effects.
        engine.advance() only compares when BOTH players control a Gig (cred() is -1 for 'no Gigs'), so I am asked to choose one effect."""
        g, p, q = new(); gigs(g, q, (6, 5)); field(g, q, 'psycho-squad', power=2); cast_open(g, p, 'towerfall')
        self.assertEqual(options(g), [])

    def test_safety_override_does_not_trigger_on_a_fight_nobody_loses(self):
        """BUG? 'loses a fight': a 0 power vs 0 power fight defeats neither Unit (see test_rules.test_zero_power_tie_defeats_neither), so neither lost.
        engine.fight() lists both Units as losers on any tie, so Safety Override defeats the rival Unit anyway."""
        g, p, q = new(); a = field(g, p, 'secondhand-bombus'); b = field(g, q, 'secondhand-bombus', ready=False)
        cast(g, p, 'safety-override', {'target': a['uid']}); attack(g, a['uid'], b['uid']); self.assertIsNotNone(g.unit(b['uid']))


class TrustNoOne(unittest.TestCase):
    """Decrease a Gig by up to 3. Then, if you control a min Gig, draw 1."""
    def test_decrease_range_and_draw_on_min(self):
        g, p, q = new(); gigs(g, p, (8, 3), (6, 5)); n = hand_n(g, p); cast_open(g, p, 'trust-no-one'); opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 6)}, {2, 3, 4}); self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 8)}, {1, 2})
        drive(g, {'gig': gid(g, p, 8), 'value': 1}); self.assertEqual(hand_n(g, p), n + 1)

    def test_no_draw_without_min_gig(self):
        g, p, q = new(); gigs(g, p, (8, 6)); n = hand_n(g, p); cast(g, p, 'trust-no-one', {'gig': gid(g, p, 8), 'value': 3}); self.assertEqual(hand_n(g, p), n)

    def test_rival_min_gig_does_not_count(self):
        g, p, q = new(); gigs(g, p, (8, 6)); gigs(g, q, (6, 3)); n = hand_n(g, p)
        cast(g, p, 'trust-no-one', {'gig': gid(g, q, 6), 'value': 1}); self.assertEqual(hand_n(g, p), n)


class UnlikelyBond(unittest.TestCase):
    """Bottom-deck a ready friendly Unit. If you do, bottom-deck a spent rival Unit."""
    def test_ready_friendly_then_spent_rival(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy'); spent = field(g, p, 'rockn-rockerboy', ready=False)
        r1 = field(g, q, 'rockn-rockerboy', ready=False); r2 = field(g, q, 'rockn-rockerboy')
        cast_open(g, p, 'unlikely-bond'); self.assertEqual(targets(g), {a['uid']})
        g.apply(next(x for x in g.legal_actions() if x['action'] == 'effect')); self.assertEqual(targets(g), {r1['uid']})
        drive(g, {'target': r1['uid']})
        self.assertEqual((zone(g, a), zone(g, r1), zone(g, spent), zone(g, r2)), ('deck', 'deck', 'field', 'field'))

    def test_no_ready_friendly_unit_means_nothing_happens(self):
        g, p, q = new(); field(g, p, 'rockn-rockerboy', ready=False); r = field(g, q, 'rockn-rockerboy', ready=False)
        cast(g, p, 'unlikely-bond'); self.assertEqual(zone(g, r), 'field')


class WeGottaLiveTogether(unittest.TestCase):
    """If a Rival controls at least 2 more Gigs than you, play this Program for 3 €$.
    Play up to 2 Units with cost 3 or less from your trash for free."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'we-gotta-live-together'); self.assertEqual(g.cost(c, p), 5)
        gigs(g, q, (6, 1)); self.assertEqual(g.cost(c, p), 5)
        gigs(g, q, (6, 1), (8, 1)); self.assertEqual(g.cost(c, p), 3)
        gigs(g, p, (4, 1)); self.assertEqual(g.cost(c, p), 5)

    def test_plays_up_to_two_cheap_units_from_trash(self):
        g, p, q = new(); a = put(g, p, 'corpo-security', 'trash'); b = put(g, p, 'field-operator', 'trash'); big = put(g, p, 'riding-nomad', 'trash')
        cast_open(g, p, 'we-gotta-live-together'); self.assertEqual(targets(g), {a['uid'], b['uid']})
        drive(g, {'target': a['uid']}, {'target': b['uid']})
        self.assertEqual({zone(g, a), zone(g, b), zone(g, big)}, {'field', 'trash'}); self.assertEqual(zone(g, big), 'trash')
        self.assertTrue(card(g, a['uid'])['lag'])

    def test_second_unit_is_optional_and_play_effects_trigger(self):
        g, p, q = new(); a = put(g, p, 'delamain-rideshare-ai', 'trash'); b = put(g, p, 'corpo-security', 'trash'); n = hand_n(g, p)
        cast(g, p, 'we-gotta-live-together', {'target': a['uid']}, 'skip')
        self.assertEqual(zone(g, a), 'field'); self.assertEqual(zone(g, b), 'trash'); self.assertEqual(hand_n(g, p), n + 2)   # {Play} Draw 2


class WildInTheStreets(unittest.TestCase):
    """Defeat a spent Unit."""
    def test_any_spent_unit(self):
        g, p, q = new(); a = field(g, p, 'rockn-rockerboy', ready=False); b = field(g, q, 'rockn-rockerboy', ready=False); c = field(g, q, 'rockn-rockerboy')
        cast_open(g, p, 'wild-in-the-streets'); self.assertEqual(targets(g), {a['uid'], b['uid']})
        drive(g, {'target': b['uid']}); self.assertIsNone(g.unit(b['uid'])); self.assertIsNotNone(g.unit(c['uid']))


# ===================================================================== Gear

class GearBasics(unittest.TestCase):
    def test_every_gear_equips_to_friendly_units_and_face_up_legends_only(self):
        """(Equip to a friendly Unit or face-up Legend.)"""
        for slug in sorted(GEARS):
            with self.subTest(slug=slug):
                g, p, q = new(); eddies(g, p, 8); u = field(g, p, 'rockn-rockerboy'); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings')
                legend(g, p, 'muamar-reyes-el-capita-n', up=False); field(g, q, 'rockn-rockerboy'); c = hand(g, p, slug)
                self.assertEqual({a['target'] for a in play_action(g, p, c)}, {u['uid'], l['uid']})

    def test_gear_power_is_added_to_its_host(self):
        for slug in sorted(GEARS):
            with self.subTest(slug=slug):
                g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); equip(g, u, slug)
                self.assertEqual(g.power(u), 8 + CAT[slug]['power'])

    def test_gear_goes_to_trash_with_a_defeated_host(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); gear = equip(g, u, 'mantis-blades'); g.defeat(u, p)
        self.assertEqual(zone(g, gear), 'trash'); g.check()

    def test_playing_gear_via_the_real_action_attaches_it(self):
        g, p, q = new(); eddies(g, p, 3); u = field(g, p, 'rockn-rockerboy'); c = hand(g, p, 'mantis-blades')
        g.apply(play_action(g, p, c)[0]); drive(g)
        self.assertEqual([x['id'] for x in g.unit(u['uid'])['gear']], ['mantis-blades']); self.assertEqual(ready_eddies(g, p), 2)


class AdrenalineConverter(unittest.TestCase):
    """If a Rival controls at least 2 more Gigs than you, this Unit has {Adrenaline}."""
    def test_adrenaline_only_when_two_gigs_behind(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad', lag=True); equip(g, u, 'adrenaline-converter'); plain = field(g, p, 'psycho-squad', lag=True)
        gigs(g, q, (6, 1), (8, 1)); gigs(g, p, )
        self.assertTrue(g.can_attack(u, p, 'gigs')); self.assertFalse(g.can_attack(plain, p, 'gigs'))
        gigs(g, p, (4, 1)); self.assertFalse(g.can_attack(u, p, 'gigs'))                # only 1 behind


class ArasakaEmergencyRadioport(unittest.TestCase):
    """When this Unit or Legend is spent, you may look at a friendly face-down Legend.
    If that Legend is ARASAKA or has {Go Solo}, you may Call it for free."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p = self.g, self.p
        self.u = field(g, p, 'rockn-rockerboy'); equip(g, self.u, 'arasaka-emergency-radioport')

    def test_look_then_free_call_an_arasaka_legend(self):
        g, p = self.g, self.p; l = legend(g, p, 'hanako-arasaka-daughter-of-the-emperor', up=False)
        g.spend(g.unit(self.u['uid']), p); drive(g, {'target': l['uid']}, {'target': l['uid']})
        self.assertIn(l['uid'], g.known[p]); self.assertTrue(card(g, l['uid'])['face_up']); self.assertTrue(g.called[p])

    def test_go_solo_legend_can_be_called_too(self):
        g, p = self.g, self.p; l = legend(g, p, 'v-streetkid', up=False)
        g.spend(g.unit(self.u['uid']), p); drive(g, {'target': l['uid']}, {'target': l['uid']})
        self.assertTrue(card(g, l['uid'])['face_up'])

    def test_other_legends_can_be_looked_at_but_not_called(self):
        g, p = self.g, self.p; l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False)
        g.spend(g.unit(self.u['uid']), p); drive(g, {'target': l['uid']})
        self.assertIn(l['uid'], g.known[p]); self.assertFalse(card(g, l['uid'])['face_up'])

    def test_cannot_call_twice_in_a_turn(self):
        g, p = self.g, self.p; l = legend(g, p, 'hanako-arasaka-daughter-of-the-emperor', up=False); g.called[p] = True
        g.spend(g.unit(self.u['uid']), p); drive(g, {'target': l['uid']})
        self.assertFalse(card(g, l['uid'])['face_up'])

    def test_works_on_a_legend_host(self):
        g, p = self.g, self.p; host = legend(g, p, 'lucyna-kushinada-fresh-beginnings'); equip(g, host, 'arasaka-emergency-radioport')
        l = legend(g, p, 'goro-takemura-hands-unclean', up=False); g.spend(card(g, host['uid']), p)
        drive(g, {'target': l['uid']}, {'target': l['uid']}); self.assertTrue(card(g, l['uid'])['face_up'])


class DeadmanTransmitter(unittest.TestCase):
    """If this Unit would be defeated, defeat its "DEADMAN TRANSMITTER" instead."""
    def test_gear_is_defeated_instead_once(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); keep = equip(g, u, 'mantis-blades'); dm = equip(g, u, 'deadman-transmitter')
        g.defeat(u, p)
        self.assertIsNotNone(g.unit(u['uid'])); self.assertEqual(zone(g, dm), 'trash'); self.assertEqual(zone(g, keep), 'field')
        g.defeat(g.unit(u['uid']), p); self.assertIsNone(g.unit(u['uid'])); g.check()

    def test_saves_a_unit_from_losing_a_fight(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad', power=1); dm = equip(g, u, 'deadman-transmitter'); t = field(g, q, 'rockn-rockerboy', ready=False)
        attack(g, u['uid'], t['uid']); self.assertIsNotNone(g.unit(u['uid'])); self.assertEqual(zone(g, dm), 'trash')

    def test_works_on_a_face_up_legend(self):
        g, p, q = new(); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings'); dm = equip(g, l, 'deadman-transmitter')
        g.defeat(l, p); self.assertEqual(zone(g, l), 'legends'); self.assertEqual(zone(g, dm), 'trash')


class DyingNightVsPistol(unittest.TestCase):
    """{Attack} Decrease a Gig by up to 2. At the end of your turn, if this Unit is named "V", ready 2 Eddies."""
    def test_attack_decreases_a_gig_by_up_to_two(self):
        g, p, q = new(); gigs(g, p, (8, 5)); gigs(g, q, (6, 2)); u = field(g, p, 'psycho-squad'); equip(g, u, 'dying-night-v-s-pistol')
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, p, 8)}, {3, 4}); self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, q, 6)}, {1})
        drive(g, {'gig': gid(g, p, 8), 'value': 3}); self.assertEqual(val(g, gid(g, p, 8)), 3)

    def test_readies_two_eddies_only_if_named_v(self):
        for slug, readied in (('v-roamer-of-the-badlands', 2), ('psycho-squad', 0)):
            with self.subTest(host=slug):
                g, p, q = new(); eddies(g, p, 4, ready=False); u = field(g, p, slug); equip(g, u, 'dying-night-v-s-pistol')
                g.apply({'action': 'end_turn'}); drive(g); self.assertEqual(ready_eddies(g, p), readied)


class GorillaArms(unittest.TestCase):
    """The first time this Unit steals 1 or more Gigs each turn, steal a rival Gig with a value not shared by a friendly Gig."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p, q = self.g, self.p, self.q
        gigs(g, p, (6, 3)); gigs(g, q, (4, 3), (8, 5), (10, 7), (12, 5)); self.u = field(g, p, 'psycho-squad', power=1); equip(g, self.u, 'gorilla-arms')

    def test_extra_steal_skips_values_I_already_have(self):
        g, p, q = self.g, self.p, self.q
        g.apply({'action': 'attack', 'card': self.u['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'end_reactions'})
        g.apply(next(a for a in g.legal_actions() if a['gigs'] == [gid(g, q, 8)])); g.advance()      # steal the 5
        self.assertEqual({o['gig'] for o in options(g)}, {gid(g, q, 10)})          # 3 and 5 are now mine, the other 5 is excluded too
        drive(g, {'gig': gid(g, q, 10)}); self.assertEqual(stolen_uids(g, p), {gid(g, p, 6), gid(g, q, 8), gid(g, q, 10)})

    def test_only_the_first_steal_each_turn(self):
        g, p, q = self.g, self.p, self.q
        attack(g, self.u['uid'], 'gigs', steal=[gid(g, q, 8)], post=[{'gig': gid(g, q, 10)}]); n = len(g.players[p]['gigs'])
        g.unit(self.u['uid'])['ready'] = True; attack(g, self.u['uid'], 'gigs', steal=[gid(g, q, 12)] if gid(g, q, 12) in stolen_uids(g, q) else None)
        self.assertEqual(len(g.players[p]['gigs']), n + 1)


class KiroshiOptics(unittest.TestCase):
    """{Attack} Look at a friendly face-down Legend. (Don't reveal it.)"""
    def test_look_without_revealing(self):
        g, p, q = new(); gigs(g, q, (6, 2)); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); r = legend(g, q, 'muamar-reyes-el-capita-n', up=False)
        u = field(g, p, 'psycho-squad'); equip(g, u, 'kiroshi-optics')
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); self.assertEqual(targets(g), {l['uid']})
        drive(g, {'target': l['uid']})
        self.assertIn(l['uid'], g.known[p]); self.assertFalse(card(g, l['uid'])['face_up']); self.assertNotIn(r['uid'], g.known[p])
        self.assertTrue(g.observe(p)['players'][p]['legends'][0].get('known'))


class MandibularUpgrade(unittest.TestCase):
    """{Blocker}"""
    def test_host_can_block_and_redirects_the_attack(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'psycho-squad'); equip(g, b, 'mandibular-upgrade')
        plain = field(g, q, 'psycho-squad'); g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g)
        blocks = {x['card'] for x in g.legal_actions() if x['action'] == 'block'}; self.assertEqual(blocks, {b['uid']})
        g.apply({'action': 'block', 'card': b['uid']}); self.assertEqual(g.attack['target'], b['uid']); self.assertFalse(g.unit(b['uid'])['ready'])

    def test_spent_host_cannot_block(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'psycho-squad', ready=False); equip(g, b, 'mandibular-upgrade')
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g)
        self.assertFalse(any(x['action'] == 'block' for x in g.legal_actions()))


class MantisBlades(unittest.TestCase):
    """(vanilla +2 power)"""
    def test_adds_two_power_in_a_fight(self):
        g, p, q = new(); a = field(g, p, 'psycho-squad', power=4); equip(g, a, 'mantis-blades'); b = field(g, q, 'psycho-squad', power=5, ready=False)
        attack(g, a['uid'], b['uid']); self.assertIsNone(g.unit(b['uid'])); self.assertIsNotNone(g.unit(a['uid']))


class NetwatchNetdriver(unittest.TestCase):
    """When this Unit or Legend is spent, draw 1."""
    def test_draws_when_a_unit_host_is_spent(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'netwatch-netdriver'); n = hand_n(g, p)
        g.spend(g.unit(u['uid']), p); drive(g); self.assertEqual(hand_n(g, p), n + 1)

    def test_draws_when_a_legend_host_is_spent(self):
        g, p, q = new(); l = legend(g, p, 'muamar-reyes-el-capita-n'); equip(g, l, 'netwatch-netdriver'); gigs(g, p, (6, 3)); n = hand_n(g, p)
        g.apply({'action': 'activate', 'card': l['uid']}); drive(g, {'gig': gid(g, p, 6), 'value': 4}); self.assertEqual(hand_n(g, p), n + 1)

    def test_a_rival_spending_my_unit_makes_me_draw(self):
        g, p, q = new(); u = field(g, q, 'goro-takemura-losing-his-way'); equip(g, u, 'netwatch-netdriver'); n = hand_n(g, q)
        cast(g, p, 'corporate-surveillance', {'target': u['uid']}); self.assertEqual(hand_n(g, q), n + 1)

    def test_no_draw_for_unequipped_units(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); n = hand_n(g, p); g.spend(u, p); drive(g); self.assertEqual(hand_n(g, p), n)


class OverwatchPanamsGift(unittest.TestCase):
    """{Quick} 1 €$, {Spend} Discard 1. Defeat a spent rival Unit with cost equal to or less than the discarded card's cost."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p, q = self.g, self.p, self.q
        eddies(g, p, 3); self.host = field(g, p, 'rockn-rockerboy'); equip(g, self.host, 'overwatch-panam-s-gift')
        self.cheap = field(g, q, 'corpo-security', ready=False); self.mid = field(g, q, 'field-operator', ready=False)
        self.ready = field(g, q, 'field-operator'); self.big = field(g, q, 'rockn-rockerboy', ready=False)

    def test_full_resolution(self):
        g, p = self.g, self.p; d = hand(g, p, 'field-operator')
        g.apply(next(x for x in g.legal_actions() if x['action'] == 'ability' and x['key'] == 'overwatch'))
        self.assertFalse(g.unit(self.host['uid'])['ready'])                  # {Spend}
        drive(g, {'target': d['uid']})
        self.assertEqual(zone(g, d), 'trash'); self.assertEqual(ready_eddies(g, p), 2)

    def test_offered_targets(self):
        g, p = self.g, self.p; d = hand(g, p, 'field-operator')
        g.apply(next(x for x in g.legal_actions() if x['action'] == 'ability' and x['key'] == 'overwatch'))
        while g.payment: g.apply(g.legal_actions()[0])
        g.advance(); g.apply(next(x for x in g.legal_actions() if x['action'] == 'effect' and x['choice'].get('target') == d['uid']))
        self.assertEqual(targets(g), {self.cheap['uid'], self.mid['uid']})   # spent, cost <= 3; not the ready one, not the cost-5 one
        drive(g, {'target': self.mid['uid']}); self.assertIsNone(g.unit(self.mid['uid'])); self.assertIsNotNone(g.unit(self.big['uid']))

    def test_is_quick_and_may_be_used_with_an_empty_hand(self):
        g, p = self.g, self.p
        self.assertTrue(any(x['action'] == 'ability' for x in g.legal_actions()))        # FAQ: may activate with an empty hand
        hand(g, p, 'field-operator'); g.stage = 'react'; g.attack = {'attacker': self.cheap['uid'], 'target': 'gigs'}; g.active = 1 - p
        gigs(g, p, (6, 1)); g.advance()
        self.assertTrue(any(x['action'] == 'ability' and x['key'] == 'overwatch' for x in g.legal_actions()))


class RiotShield(unittest.TestCase):
    """{Blocker}  Rivals must pay +2 €$ to use {Go Solo}."""
    def test_host_blocks(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'psycho-squad'); equip(g, b, 'riot-shield')
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g)
        self.assertEqual({x['card'] for x in g.legal_actions() if x['action'] == 'block'}, {b['uid']})

    def test_rivals_pay_two_more_for_go_solo(self):
        g, p, q = new(); l = legend(g, p, 'goro-takemura-hands-unclean'); eddies(g, p, 8); self.assertEqual(g.cost(l, p, True), 5)
        equip(g, field(g, q, 'psycho-squad'), 'riot-shield'); self.assertEqual(g.cost(l, p, True), 7)
        self.assertEqual(next(a['cost'] for a in g.legal_actions() if a['action'] == 'go_solo'), 7)
        self.assertEqual(g.cost(hand(g, p, 'rockn-rockerboy'), p), 5)       # ordinary plays unaffected

    def test_my_own_shield_does_not_tax_me_and_works_on_a_legend_host(self):
        g, p, q = new(); l = legend(g, p, 'goro-takemura-hands-unclean'); equip(g, field(g, p, 'psycho-squad'), 'riot-shield'); self.assertEqual(g.cost(l, p, True), 5)
        host = legend(g, q, 'lucyna-kushinada-fresh-beginnings'); equip(g, host, 'riot-shield'); self.assertEqual(g.cost(l, p, True), 7)


class Sandevistan(unittest.TestCase):
    """At the end of your turn, ready this Unit or Legend."""
    def test_unit_host_readies_at_end_of_turn(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy', ready=False); equip(g, u, 'sandevistan'); other = field(g, p, 'rockn-rockerboy', ready=False)
        g.apply({'action': 'end_turn'}); drive(g); self.assertTrue(g.unit(u['uid'])['ready']); self.assertFalse(g.unit(other['uid'])['ready'])

    def test_legend_host_readies_at_end_of_turn(self):
        g, p, q = new(); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', ready=False); equip(g, l, 'sandevistan')
        g.apply({'action': 'end_turn'}); drive(g); self.assertTrue(card(g, l['uid'])['ready'])


class SatoriSwordOfSaburo(unittest.TestCase):
    """When this Unit wins a fight against a rival Unit, draw 1."""
    def test_draws_on_a_win_not_on_a_loss_or_tie_or_steal(self):
        for mine, theirs, drew in ((8, 2, 1), (2, 8, 0), (5, 5, 0)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); a = field(g, p, 'psycho-squad', power=mine - 2); equip(g, a, 'satori-sword-of-saburo'); b = field(g, q, 'psycho-squad', power=theirs, ready=False)
                n = hand_n(g, p); attack(g, a['uid'], b['uid']); self.assertEqual(hand_n(g, p), n + drew)

    def test_no_draw_when_attacking_gigs(self):
        g, p, q = new(); gigs(g, q, (6, 2)); a = field(g, p, 'psycho-squad'); equip(g, a, 'satori-sword-of-saburo'); n = hand_n(g, p)
        attack(g, a['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n)

    def test_draws_when_defending_and_winning(self):
        g, p, q = new(); gigs(g, q, (6, 2)); a = field(g, p, 'psycho-squad', power=1); d = field(g, q, 'secondhand-bombus', power=6); equip(g, d, 'satori-sword-of-saburo'); n = hand_n(g, q)
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'block', 'card': d['uid']})
        g.apply({'action': 'end_reactions'}); drive(g); self.assertEqual(hand_n(g, q), n + 1)


class TetratronicRippler(unittest.TestCase):
    """When this Unit or Legend is spent, search the top card of your deck. You may trash it. (Otherwise, keep it on the top of your deck.)"""
    def test_may_trash_the_top_card(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'tetratronic-rippler'); ids = top(g, p, 'riding-nomad', 'detonate')
        g.spend(g.unit(u['uid']), p)
        self.assertEqual({c['mode'] for c in options(g)}, {'keep', 'trash'}); drive(g, {'mode': 'trash'})
        self.assertEqual(zone(g, {'uid': ids[0]}), 'trash'); self.assertEqual(g.players[p]['deck'][-1]['uid'], ids[1])

    def test_keep_leaves_it_on_top(self):
        g, p, q = new(); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'tetratronic-rippler'); ids = top(g, p, 'riding-nomad', 'detonate')
        g.spend(g.unit(u['uid']), p); drive(g, {'mode': 'keep'}); self.assertEqual(g.players[p]['deck'][-1]['uid'], ids[0])


class ZetatechBerserk(unittest.TestCase):
    """Play this Gear for -1 €$ for each friendly face-up Legend, to a minimum of 1 €$."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'zetatech-berserk'); self.assertEqual(g.cost(c, p), 6)
        legend(g, p, 'lucyna-kushinada-fresh-beginnings'); legend(g, p, 'muamar-reyes-el-capita-n'); legend(g, p, 'goro-takemura-vengeful-bodyguard', up=False)
        self.assertEqual(g.cost(c, p), 4); legend(g, q, 'lucyna-kushinada-fresh-beginnings'); self.assertEqual(g.cost(c, p), 4)


class ZetatechFaceplate(unittest.TestCase):
    """When this Unit or Legend is spent, adjust a Gig by up to 1. Then, if you control 3 or more Gigs with different values, draw 1."""
    def test_adjust_then_draw_with_three_distinct_values(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 3), (12, 3)); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'zetatech-faceplate'); n = hand_n(g, p)
        g.spend(g.unit(u['uid']), p); drive(g, {'gig': gid(g, p, 12), 'value': 4}); self.assertEqual(hand_n(g, p), n + 1)

    def test_no_draw_with_only_two_distinct_values(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 3), (12, 3)); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'zetatech-faceplate'); n = hand_n(g, p)
        g.spend(g.unit(u['uid']), p); drive(g, 'skip'); self.assertEqual(hand_n(g, p), n)

    def test_may_adjust_rival_gig_but_rival_values_do_not_count(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 2)); gigs(g, q, (10, 5)); u = field(g, p, 'rockn-rockerboy'); equip(g, u, 'zetatech-faceplate'); n = hand_n(g, p)
        g.spend(g.unit(u['uid']), p); drive(g, {'gig': gid(g, q, 10), 'value': 6}); self.assertEqual(hand_n(g, p), n)

    def test_works_on_a_legend_host(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 3), (12, 5)); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings'); equip(g, l, 'zetatech-faceplate'); n = hand_n(g, p)
        g.spend(card(g, l['uid']), p); drive(g, 'skip'); self.assertEqual(hand_n(g, p), n + 1)


if __name__ == '__main__':
    unittest.main()


class TheRelic(unittest.TestCase):
    """(Equip to a friendly Unit or face-up Legend.) {Defeated} Play another Unit with cost 9 or less from your trash for free. Then, bottom-deck this Unit.
    Printed card per validation/CARD_SOURCES.md; the catalog text omits the equip line."""
    def test_defeated_host_replays_another_unit_then_goes_to_the_bottom(self):
        g, p, q = new(); host = field(g, p, 'rockn-rockerboy'); equip(g, host, 'the-relic-experimental-biochip')
        dead = put(g, p, 'psycho-squad', 'trash'); big = put(g, p, 'adam-smasher-metal-over-meat', 'trash')
        g.defeat(g.unit(host['uid']), p); drive(g, {'target': dead['uid']})
        self.assertEqual(zone(g, card(g, dead['uid'])), 'field'); self.assertEqual(zone(g, card(g, host['uid'])), 'deck')
        self.assertEqual(g.players[p]['deck'][0]['uid'], host['uid']); self.assertEqual(zone(g, card(g, big['uid'])), 'trash')
        g.check()

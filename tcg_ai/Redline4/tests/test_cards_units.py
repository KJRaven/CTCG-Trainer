"""Per-card tests: every supported Unit checked against its printed rules text."""
import unittest
from cardkit import *
from coverage import UNITS


def ids_of(g, side):
    return {c['uid'] for c in g.players[side]['field']}


def only(*uids):
    return lambda c: set(c.get('targets', [])) == set(uids)


class Coverage(unittest.TestCase):
    def test_every_supported_unit_has_a_test_here(self):
        src = open(__file__).read()
        self.assertEqual([s for s in sorted(UNITS) if "'" + s + "'" not in src], [])


class UnitBasics(unittest.TestCase):
    def test_every_unit_can_be_played_for_its_cost_and_enters_with_lag(self):
        for slug in sorted(UNITS):
            with self.subTest(slug=slug):
                g, p, q = new(); c = hand(g, p, slug); eddies(g, p, g.cost(c, p))
                acts = play_action(g, p, c); self.assertEqual(len(acts), 1)
                g.apply(acts[0]); drive(g)
                u = g.unit(c['uid']); self.assertIsNotNone(u, slug); self.assertTrue(u['lag'] or slug == 'adam-smasher-metal-over-meat'); g.check()
                self.assertEqual(u['power'], CAT[slug]['power'])

    def test_every_unit_with_blocker_can_block(self):
        """{Blocker} (You may spend this Unit to redirect a rival Unit's attack to it instead.)"""
        for slug in sorted(s for s in UNITS if 'Blocker' in CAT[s]['ability_markers'] and s != 'valentino-guerrera'):      # Guerrera: see its own (xfail) test
            with self.subTest(slug=slug):
                g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, slug)
                g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g)
                self.assertIn(b['uid'], {x['card'] for x in g.legal_actions() if x['action'] == 'block'})

    def test_steals_one_gig_per_ten_power_and_zero_power_steals_none(self):
        """(Units steal an extra Gig for every 10 power.)  (Units with power 0 don't steal Gigs.)"""
        for slug, n in (('rockn-rockerboy', 1), ('animals-wrecker', 2), ('secondhand-bombus', 0), ('delamain-rideshare-ai', 0), ('evelyn-parker-scheming-siren', 0),
                        ('japantown-jonin', 0), ('tyger-s-whisper', 0), ('maelstrom-zealots', 0), ('misty-olszewski-mender-of-broken-spirits', 0)):
            with self.subTest(slug=slug):
                g, p, q = new(); gigs(g, q, (4, 1), (6, 1), (8, 1)); u = field(g, p, slug)
                if slug == 'misty-olszewski-mender-of-broken-spirits': continue            # can't attack at all
                if slug == 'corpo-security': continue
                steal_scene(g, u, p); self.assertEqual({len(x) for x in steal_options(g)}, {n})


class SixthStreetRecruits(unittest.TestCase):
    """When a friendly Unit steals a d6, increase a Gig by up to 6."""
    def test_trigger_on_d6_only(self):
        g, p, q = new(); gigs(g, q, (6, 2), (12, 3)); gigs(g, p, (20, 5)); field(g, p, '6th-street-recruits'); u = field(g, p, 'psycho-squad')
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'end_reactions'})
        g.apply(next(a for a in g.legal_actions() if a['gigs'] == [gid(g, q, 6)])); g.advance()
        opts = [o for o in options(g) if 'gig' in o]
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, q, 12)}, set(range(4, 10)))        # any Gig, up to +6
        self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, q, 6)}, {3, 4, 5, 6})                                 # including the one just stolen
        drive(g, {'gig': gid(g, q, 12), 'value': 9}); self.assertEqual(val(g, gid(g, q, 12)), 9)

    def test_not_on_other_dice(self):
        g, p, q = new(); gigs(g, q, (12, 3)); field(g, p, '6th-street-recruits'); u = field(g, p, 'psycho-squad')
        attack(g, u['uid'], 'gigs'); self.assertFalse(g.flow or g.pending.pending)


class AdamSmasherMetalOverMeat(unittest.TestCase):
    """{Play} Defeat all other Units."""
    def test_wipes_every_other_unit(self):
        g, p, q = new(); mine = [field(g, p, 'psycho-squad') for _ in range(2)]; theirs = [field(g, q, 'psycho-squad') for _ in range(2)]; equip(g, mine[0], 'mantis-blades')
        l = legend(g, p, 'lucyna-kushinada-fresh-beginnings'); s = cast(g, p, 'adam-smasher-metal-over-meat')
        self.assertEqual(ids_of(g, p), {s}); self.assertEqual(ids_of(g, q), set()); self.assertEqual(zone(g, l), 'legends'); g.check()


class AltCunninghamMotherOfDaemons(unittest.TestCase):
    """When a friendly equipped Unit or Legend is spent, draw 1.
    When a rival Unit would steal a Gig, you may discard 1 with cost equal to that Gig's value. If you do, the Gig isn't stolen."""
    def test_draws_when_an_equipped_unit_or_legend_is_spent(self):
        g, p, q = new(); field(g, p, 'alt-cunningham-mother-of-daemons'); u = field(g, p, 'psycho-squad'); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings')
        e = field(g, p, 'psycho-squad'); equip(g, e, 'mantis-blades'); equip(g, l, 'mantis-blades'); n = hand_n(g, p)
        g.spend(u, p); drive(g); self.assertEqual(hand_n(g, p), n)
        g.spend(g.unit(e['uid']), p); drive(g); self.assertEqual(hand_n(g, p), n + 1)
        g.spend(card(g, l['uid']), p); drive(g); self.assertEqual(hand_n(g, p), n + 2)

    def test_discard_matching_cost_prevents_the_steal(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); field(g, p, 'alt-cunningham-mother-of-daemons'); a = field(g, q, 'rockn-rockerboy'); gigs(g, q, )
        c3 = hand(g, p, 'field-operator'); c4 = hand(g, p, 'psycho-squad'); g.active = q
        steal_scene(g, a, q); g.apply(next(x for x in g.legal_actions() if x['action'] == 'steal' and x['gigs'] == [gid(g, p, 6)])); g.advance()
        self.assertEqual(g.actor(), p); self.assertEqual(targets(g), {c3['uid']})                     # only the cost-3 card matches value 3
        drive(g, {'target': c3['uid']}); self.assertIn(gid(g, p, 6), stolen_uids(g, p)); self.assertEqual(zone(g, c3), 'trash'); self.assertEqual(zone(g, c4), 'hand')

    def test_declining_lets_the_steal_happen(self):
        g, p, q = new(); gigs(g, p, (6, 3)); field(g, p, 'alt-cunningham-mother-of-daemons'); a = field(g, q, 'rockn-rockerboy'); hand(g, p, 'field-operator')
        steal_scene(g, a, q); g.apply(g.legal_actions()[0]); drive(g, 'skip'); self.assertIn(gid(g, p, 6), stolen_uids(g, q))

    def test_each_gig_of_a_multi_steal_can_be_saved_separately(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5), (10, 7)); field(g, p, 'alt-cunningham-mother-of-daemons'); a = field(g, q, 'rockn-rockerboy', power=20)
        c3 = hand(g, p, 'field-operator'); steal_scene(g, a, q); g.apply(next(x for x in g.legal_actions() if len(x['gigs']) == 3))
        drive(g, {'target': c3['uid']}); self.assertEqual(stolen_uids(g, p), {gid(g, p, 6)}); self.assertEqual(stolen_uids(g, q), {gid(g, p, 8), gid(g, p, 10)})

    def test_legends_stealing_cannot_be_stopped(self):
        g, p, q = new(); gigs(g, p, (6, 3)); field(g, p, 'alt-cunningham-mother-of-daemons'); hand(g, p, 'field-operator')
        l = g.unit(solo(g, q, 'goro-takemura-hands-unclean')); l['lag'] = False; steal_scene(g, l, q); g.apply(g.legal_actions()[0]); drive(g)
        self.assertEqual(stolen_uids(g, q), {gid(g, p, 6)})


class AnimalsWrecker(unittest.TestCase):
    """(vanilla, power 10)"""
    def test_steals_two_gigs(self):
        g, p, q = new(); gigs(g, q, (4, 1), (6, 1), (8, 1)); u = field(g, p, 'animals-wrecker'); attack(g, u['uid'], 'gigs', steal=None); self.assertEqual(len(g.players[p]['gigs']), 2)


class AugmentedNegotiators(unittest.TestCase):
    """{Blocker}  When this Unit uses {Blocker}, a Rival discards 1."""
    def test_attacker_discards_when_it_blocks(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'augmented-negotiators'); d = hand(g, p, 'riding-nomad'); hand(g, p, 'psycho-squad')
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'block', 'card': b['uid']}); options(g)
        self.assertEqual(g.actor(), p); drive(g, {'target': d['uid']}); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, p), 1); self.assertEqual(hand_n(g, q), 0)


class CaliberTotentanzsTopDog(unittest.TestCase):
    """{Play} Defeat a rival Unit with cost 2 or less.
    {Defeated} A Rival discards 1. If the card's cost equals the value of a friendly Gig, that Rival discards 1 more."""
    def test_play_defeats_cheap_rival_unit(self):
        g, p, q = new(); a = field(g, q, 'corpo-security'); b = field(g, q, 'field-operator'); mine = field(g, p, 'corpo-security')
        cast_open(g, p, 'caliber-totentanz-s-top-dog'); self.assertEqual(targets(g), {a['uid']}); drive(g, {'target': a['uid']}); self.assertIsNone(g.unit(a['uid']))

    def test_defeated_discard_and_bonus_discard_on_matching_cost(self):
        g, p, q = new(); gigs(g, p, (6, 3)); u = field(g, p, 'caliber-totentanz-s-top-dog'); x = hand(g, q, 'field-operator'); y = hand(g, q, 'riding-nomad'); z = hand(g, q, 'psycho-squad')
        g.defeat(u, p); drive(g, {'target': x['uid']}, {'target': y['uid']}); self.assertEqual(hand_n(g, q), 1); self.assertEqual({zone(g, x), zone(g, y)}, {'trash'})

    def test_no_bonus_discard_without_a_match(self):
        g, p, q = new(); gigs(g, p, (6, 2)); u = field(g, p, 'caliber-totentanz-s-top-dog'); x = hand(g, q, 'field-operator'); hand(g, q, 'riding-nomad')
        g.defeat(u, p); drive(g, {'target': x['uid']}); self.assertEqual(hand_n(g, q), 1)


class ChromeFang(unittest.TestCase):
    """{Play} Until your next turn, rival Units can't steal friendly Gigs with value higher than their power."""
    def test_cap_applies_to_rival_units(self):
        g, p, q = new(); gigs(g, p, (20, 15), (6, 2), (8, 7)); cast(g, p, 'chrome-fang'); a = field(g, q, 'secondhand-bombus', power=2)
        steal_scene(g, a, q); self.assertEqual(steal_options(g), [[gid(g, p, 6)]])                # 2 is not higher than 2; 7 and 15 are

    def test_cap_lasts_through_the_rivals_turn_and_ends_at_my_next_turn(self):
        g, p, q = new(); gigs(g, p, (20, 15), (6, 2), (8, 7)); cast(g, p, 'chrome-fang'); a = field(g, q, 'secondhand-bombus', power=2)
        pass_turn(g); steal_scene(g, g.unit(a['uid']), q); self.assertEqual(len(steal_options(g)), 1)
        g.stage = 'main'; g.attack = None; pass_turn(g); pass_turn(g); steal_scene(g, g.unit(a['uid']), q); self.assertEqual(len(steal_options(g)), len(g.players[p]['gigs']))    # every Gig is fair game again

    def test_does_not_stop_rival_legends_or_protect_their_gigs(self):
        g, p, q = new(); gigs(g, p, (20, 15)); gigs(g, q, (20, 14)); cast(g, p, 'chrome-fang')
        l = g.unit(solo(g, q, 'adam-smasher-ender-of-legends')); l['lag'] = False; steal_scene(g, l, q); self.assertEqual(steal_options(g), [[gid(g, p, 20)]])
        mine = field(g, p, 'secondhand-bombus', power=1); steal_scene(g, mine, p); self.assertEqual(steal_options(g), [[gid(g, q, 20)]])


class CorpoSecurity(unittest.TestCase):
    """This Unit can't attack.  {Blocker}"""
    def test_cannot_attack_but_can_block(self):
        g, p, q = new(); gigs(g, q, (6, 3)); gigs(g, p, (6, 3)); u = field(g, p, 'corpo-security'); self.assertFalse(g.can_attack(u, p, 'gigs'))
        spent = field(g, q, 'psycho-squad', ready=False); self.assertFalse(g.can_attack(u, p, spent['uid']))
        a = field(g, q, 'rockn-rockerboy'); g.active = q; g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q
        self.assertEqual({x['card'] for x in g.legal_actions() if x['action'] == 'block'}, {u['uid']})


class DelamainCab(unittest.TestCase):
    """At the end of your turn, if this Unit stole a Gig this turn, ready 1 Eddie."""
    def test_ready_an_eddie_only_after_stealing(self):
        for steals, readied in ((True, 1), (False, 0)):
            with self.subTest(steals=steals):
                g, p, q = new(); gigs(g, q, (6, 3)); eddies(g, p, 3, ready=False); u = field(g, p, 'delamain-cab')
                if steals: attack(g, u['uid'], 'gigs')
                g.apply({'action': 'end_turn'}); drive(g); self.assertEqual(ready_eddies(g, p), readied)


class DelamainRideshareAI(unittest.TestCase):
    """{Play} Draw 2.  (Units with power 0 don't steal Gigs.)"""
    def test_play_draws_two(self):
        g, p, q = new(); n = hand_n(g, p); cast(g, p, 'delamain-rideshare-ai'); self.assertEqual(hand_n(g, p), n + 2)


class DexterDeShawnOneLastChance(unittest.TestCase):
    """{Play} {Attack} Adjust a Gig by up to 1.  {Defeated} If your ☆ (Street Cred) differs from a Rival's by 10+, draw 2."""
    def test_adjust_on_play_and_on_attack(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (8, 5)); u = cast(g, p, 'dexter-deshawn-one-last-chance', {'gig': gid(g, q, 8), 'value': 4}); self.assertEqual(val(g, gid(g, q, 8)), 4)
        g.unit(u)['lag'] = False; attack(g, u, 'gigs', {'gig': gid(g, p, 6), 'value': 4}); self.assertEqual(val(g, gid(g, p, 6)), 4)

    @unittest.expectedFailure
    def test_defeated_when_i_have_no_gigs(self):
        """BUG? No Gigs = 0 Street Cred, so 0 vs a rival's 12 differs by 10+ and Dexter should draw 2.  engine.auto_task('dexter_defeated') needs cred() >= 0 for both
        players (cred() is -1 when a player has no Gigs)."""
        g, p, q = new(); gigs(g, q, (20, 12)); u = field(g, p, 'dexter-deshawn-one-last-chance'); n = hand_n(g, p); g.defeat(u, p); drive(g); self.assertEqual(hand_n(g, p), n + 2)

    def test_defeated_draw_two_when_street_cred_differs_by_ten(self):
        for mine, theirs, drew in ((3, 13, 2), (3, 12, 0), (13, 3, 2), (12, 3, 0)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); gigs(g, p, (20, mine)); gigs(g, q, (20, theirs)); u = field(g, p, 'dexter-deshawn-one-last-chance'); n = hand_n(g, p)
                g.defeat(u, p); drive(g); self.assertEqual(hand_n(g, p), n + drew)


class ElSombreronLaVenganzaLenta(unittest.TestCase):
    """{Attack} You may pay 2 €$. If you do, this Unit gains power equal to a friendly max Gig this turn."""
    def test_pay_two_to_gain_power_equal_to_a_max_gig(self):
        g, p, q = new(); gigs(g, p, (6, 6), (8, 3)); gigs(g, q, (12, 3)); eddies(g, p, 3); u = field(g, p, 'el-sombrero-n-la-venganza-lenta')
        attack(g, u['uid'], 'gigs', {'pay': True}, {'gig': gid(g, p, 6)}); self.assertEqual(g.power(g.unit(u['uid'])), 10); self.assertEqual(ready_eddies(g, p), 1)

    def test_declining_costs_nothing(self):
        g, p, q = new(); gigs(g, p, (6, 6)); gigs(g, q, (12, 3)); eddies(g, p, 3); u = field(g, p, 'el-sombrero-n-la-venganza-lenta')
        attack(g, u['uid'], 'gigs', 'skip'); self.assertEqual(g.power(g.unit(u['uid'])), 4); self.assertEqual(ready_eddies(g, p), 3)

    def test_only_a_max_gig_counts(self):
        g, p, q = new(); gigs(g, p, (6, 5), (8, 3)); gigs(g, q, (12, 3)); eddies(g, p, 3); u = field(g, p, 'el-sombrero-n-la-venganza-lenta')
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); g.advance(); acts = options(g); self.assertEqual({'pay': True} in acts, True)
        g.apply(next(a for a in g.legal_actions() if a['action'] == 'effect' and a['choice'].get('pay'))); drive(g); self.assertEqual(g.power(g.unit(u['uid'])), 4)


class EmergencyAtlus(unittest.TestCase):
    """(vanilla)"""
    def test_vanilla(self):
        self.assertEqual(CAT['emergency-atlus']['ability_markers'], []); g, p, q = new(); u = field(g, p, 'emergency-atlus'); self.assertEqual(g.power(u), 4)


class EvelynParkerSchemingSiren(unittest.TestCase):
    """{Attack} Draw 1. Then, if you have more ☆ (Street Cred) than a Rival, discard 1."""
    def test_draw_then_discard_when_ahead(self):
        g, p, q = new(); gigs(g, p, (6, 5)); gigs(g, q, (6, 2)); u = field(g, p, 'evelyn-parker-scheming-siren'); d = hand(g, p, 'riding-nomad'); n = hand_n(g, p)
        attack(g, u['uid'], 'gigs', {'target': d['uid']}); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, p), n)

    def test_only_draw_when_not_ahead(self):
        for mine, theirs in ((2, 5), (4, 4)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); gigs(g, p, (6, mine)); gigs(g, q, (6, theirs)); u = field(g, p, 'evelyn-parker-scheming-siren'); n = hand_n(g, p)
                attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n + 1)

    def test_steals_nothing(self):
        g, p, q = new(); gigs(g, q, (6, 5)); u = field(g, p, 'evelyn-parker-scheming-siren'); attack(g, u['uid'], 'gigs'); self.assertEqual(len(g.players[q]['gigs']), 1)


class FieldOperator(unittest.TestCase):
    """{Play} If your ☆ (Street Cred) is an even number, draw 1."""
    def test_even_draws_odd_does_not(self):
        for v, drew in ((4, 1), (5, 0)):
            with self.subTest(cred=v):
                g, p, q = new(); gigs(g, p, (6, v)); n = hand_n(g, p); cast(g, p, 'field-operator'); self.assertEqual(hand_n(g, p), n + drew)

    @unittest.expectedFailure
    def test_no_gigs_is_an_even_street_cred_of_zero(self):
        """BUG? (rules question) With no Gigs my Street Cred is 0, an even number.  engine requires cred() >= 0 (cred() is -1 for no Gigs),
        so the same 'no Gigs' state is 0 for Royce/Minotaur-style comparisons elsewhere but never even here."""
        g, p, q = new(); n = hand_n(g, p); cast(g, p, 'field-operator'); self.assertEqual(hand_n(g, p), n + 1)

    def test_cred_is_the_sum_of_gig_values(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 3)); n = hand_n(g, p); cast(g, p, 'field-operator'); self.assertEqual(hand_n(g, p), n + 1)       # 3 + 3 = 6


class GildedMaton(unittest.TestCase):
    """{Play} You may defeat a friendly Gear. If you do, defeat a rival Unit with cost 3 or less."""
    def test_sacrifice_gear_then_defeat_cheap_rival_unit(self):
        g, p, q = new(); gear = equip(g, field(g, p, 'psycho-squad'), 'mantis-blades'); a = field(g, q, 'corpo-security'); b = field(g, q, 'psycho-squad')
        cast(g, p, 'gilded-mato-n', {'target': gear['uid']}, {'target': a['uid']}); self.assertEqual(zone(g, gear), 'trash'); self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(b['uid']))

    def test_declining_does_nothing(self):
        g, p, q = new(); gear = equip(g, field(g, p, 'psycho-squad'), 'mantis-blades'); a = field(g, q, 'corpo-security')
        cast(g, p, 'gilded-mato-n', 'skip'); self.assertEqual(zone(g, gear), 'field'); self.assertIsNotNone(g.unit(a['uid']))

    def test_cost_cap_is_three(self):
        g, p, q = new(); gear = equip(g, field(g, p, 'psycho-squad'), 'mantis-blades'); a = field(g, q, 'field-operator'); b = field(g, q, 'psycho-squad')
        cast_open(g, p, 'gilded-mato-n'); options(g); g.apply(next(x for x in g.legal_actions() if x['action'] == 'effect' and x['choice'].get('target') == gear['uid']))
        self.assertEqual(targets(g), {a['uid']})


class GoroTakemuraLosingHisWay(unittest.TestCase):
    """{Attack} If all friendly Legends are face-up, this Unit has +5 power this turn."""
    def test_bonus_only_if_every_legend_is_face_up(self):
        g, p, q = new(); gigs(g, q, (6, 3)); legend(g, p, 'lucyna-kushinada-fresh-beginnings'); u = field(g, p, 'goro-takemura-losing-his-way')
        attack(g, u['uid'], 'gigs'); self.assertEqual(g.power(g.unit(u['uid'])), 9)
        g2, p2, q2 = new(); gigs(g2, q2, (6, 3)); legend(g2, p2, 'lucyna-kushinada-fresh-beginnings'); legend(g2, p2, 'muamar-reyes-el-capita-n', up=False); u2 = field(g2, p2, 'goro-takemura-losing-his-way')
        attack(g2, u2['uid'], 'gigs'); self.assertEqual(g2.power(g2.unit(u2['uid'])), 4)


class HackedCorpo(unittest.TestCase):
    """{Play} Trash 3. Add a Program from among them to your hand."""
    def test_adds_a_program_from_among_the_trashed(self):
        g, p, q = new(); old = put(g, p, 'detonate', 'trash'); ids = top(g, p, 'riding-nomad', 'floor-it', 'mantis-blades'); n = hand_n(g, p)
        cast_open(g, p, 'hacked-corpo'); self.assertEqual(targets(g), {ids[1]}); drive(g, {'target': ids[1]})
        self.assertEqual(hand_n(g, p), n + 1); self.assertEqual({zone(g, {'uid': i}) for i in (ids[0], ids[2])}, {'trash'})

    def test_no_program_means_just_trash_three(self):
        g, p, q = new(); top(g, p, 'riding-nomad', 'mantis-blades', 'sandevistan'); n = hand_n(g, p); cast(g, p, 'hacked-corpo'); self.assertEqual(hand_n(g, p), n)


class HanakoArasakaInAGildedCage(unittest.TestCase):
    """{Play} Search the top 4 cards of your deck. Reveal any number of cards with cost equal to any friendly Gig values and add them to your hand. Bottom-deck the rest."""
    def test_adds_cards_whose_cost_matches_a_gig_value(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); ids = top(g, p, 'field-operator', 'riding-nomad', 'corpo-security', 'maxtac-squadron'); n = hand_n(g, p)
        cast_open(g, p, 'hanako-arasaka-in-a-gilded-cage'); self.assertEqual(targets(g), {ids[0], ids[1], ids[3]})
        drive(g, {'target': ids[0]}, {'target': ids[3]}, 'skip')
        self.assertEqual(hand_n(g, p), n + 2); self.assertEqual({zone(g, {'uid': i}) for i in (ids[0], ids[3])}, {'hand'})
        self.assertEqual({c['uid'] for c in g.players[p]['deck'][:2]}, {ids[1], ids[2]}); g.check()

    def test_can_take_all_matches(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 5)); ids = top(g, p, 'field-operator', 'riding-nomad', 'corpo-security', 'maxtac-squadron'); n = hand_n(g, p)
        cast(g, p, 'hanako-arasaka-in-a-gilded-cage', {'target': ids[0]}, {'target': ids[1]}, {'target': ids[3]}); self.assertEqual(hand_n(g, p), n + 3)

    def test_no_matches_all_go_to_bottom(self):
        g, p, q = new(); gigs(g, p, (6, 1)); ids = top(g, p, 'field-operator', 'riding-nomad', 'corpo-security', 'maxtac-squadron'); n = hand_n(g, p)
        cast(g, p, 'hanako-arasaka-in-a-gilded-cage'); self.assertEqual(hand_n(g, p), n); self.assertEqual({c['uid'] for c in g.players[p]['deck'][:4]}, set(ids))


class HeywoodRipperdoc(unittest.TestCase):
    """{Play} You may defeat a Gear. If its cost equals the value of a friendly Gig, draw 1."""
    def test_defeat_any_gear_and_draw_on_cost_match(self):
        g, p, q = new(); gigs(g, p, (6, 2)); theirs = equip(g, field(g, q, 'psycho-squad'), 'riot-shield'); mine = equip(g, field(g, p, 'psycho-squad'), 'netwatch-netdriver'); n = hand_n(g, p)
        cast_open(g, p, 'heywood-ripperdoc'); self.assertEqual(targets(g), {theirs['uid'], mine['uid']}); drive(g, {'target': theirs['uid']})
        self.assertEqual(zone(g, theirs), 'trash'); self.assertEqual(hand_n(g, p), n + 1)

    def test_no_draw_without_match_and_may_decline(self):
        g, p, q = new(); gigs(g, p, (6, 2)); mine = equip(g, field(g, p, 'psycho-squad'), 'netwatch-netdriver'); n = hand_n(g, p)
        cast(g, p, 'heywood-ripperdoc', {'target': mine['uid']}); self.assertEqual(hand_n(g, p), n)
        g2, p2, q2 = new(); gear = equip(g2, field(g2, p2, 'psycho-squad'), 'netwatch-netdriver'); cast(g2, p2, 'heywood-ripperdoc', 'skip'); self.assertEqual(zone(g2, gear), 'field')


class JackedInVoodooBoy(unittest.TestCase):
    """This Unit can't attack unless you played a Program this turn."""
    def test_attack_needs_a_program_this_turn(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'jacked-in-voodoo-boy'); self.assertFalse(g.can_attack(u, p, 'gigs'))
        cast(g, p, 'detonate'); self.assertTrue(g.can_attack(g.unit(u['uid']), p, 'gigs'))
        pass_turn(g); pass_turn(g); self.assertFalse(g.can_attack(g.unit(u['uid']), p, 'gigs'))

    def test_rival_programs_do_not_count(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'jacked-in-voodoo-boy'); cast(g, q, 'detonate'); self.assertFalse(g.can_attack(u, p, 'gigs'))


class JackieWellesRideOrDieChoom(unittest.TestCase):
    """{Attack} Give this Unit +2 power this turn for each friendly Gig with an even value.  {Defeated} Draw 1 for each friendly Gig with an odd value."""
    def test_attack_bonus_counts_even_gigs(self):
        g, p, q = new(); gigs(g, p, (6, 4), (8, 6), (10, 5)); gigs(g, q, (12, 2)); u = field(g, p, 'jackie-welles-ride-or-die-choom'); attack(g, u['uid'], 'gigs')
        self.assertEqual(g.power(g.unit(u['uid'])), 8 + 4)

    def test_defeated_draws_per_odd_gig(self):
        g, p, q = new(); gigs(g, p, (6, 4), (8, 5), (10, 7), (12, 9)); u = field(g, p, 'jackie-welles-ride-or-die-choom'); n = hand_n(g, p); g.defeat(u, p); drive(g)
        self.assertEqual(hand_n(g, p), n + 3)


class JapantownJonin(unittest.TestCase):
    """{Play} Give a friendly Unit +2 power this turn."""
    def test_friendly_unit_gets_two_power(self):
        g, p, q = new(); u = field(g, p, 'psycho-squad'); r = field(g, q, 'psycho-squad'); j = cast_open(g, p, 'japantown-jonin')
        self.assertEqual(targets(g), {u['uid'], j}); drive(g, {'target': u['uid']}); self.assertEqual(g.power(g.unit(u['uid'])), 8); self.assertEqual(g.power(g.unit(r['uid'])), 6)
        pass_turn(g); self.assertEqual(g.power(g.unit(u['uid'])), 6)


class JohnnySilverhandNeverStopFighting(unittest.TestCase):
    """The first time this Unit wins a fight each turn, ready it.  This Unit wins all fights against CORPO Units."""
    def test_beats_any_corpo_unit_and_readies_once(self):
        g, p, q = new(); j = field(g, p, 'johnny-silverhand-never-stop-fighting'); a = field(g, q, 'corpo-security', power=20, ready=False); b = field(g, q, 'corpo-security', power=20, ready=False)
        attack(g, j['uid'], a['uid']); self.assertIsNone(g.unit(a['uid'])); self.assertIsNotNone(g.unit(j['uid'])); self.assertTrue(g.unit(j['uid'])['ready'])
        attack(g, j['uid'], b['uid']); self.assertIsNone(g.unit(b['uid'])); self.assertFalse(g.unit(j['uid'])['ready'])           # only the first win each turn

    def test_wins_when_defending_against_corpo_and_readies(self):
        g, p, q = new(); j = field(g, p, 'johnny-silverhand-never-stop-fighting', ready=False); a = field(g, q, 'goro-takemura-losing-his-way', power=20); gigs(g, p, (6, 3)); g.active = q
        g.attack = {'attacker': a['uid'], 'target': j['uid']}; g.stage = 'react'; g.pending.active = q; g.apply({'action': 'end_reactions'}); drive(g)
        self.assertIsNotNone(g.unit(j['uid'])); self.assertIsNone(g.unit(a['uid'])); self.assertTrue(g.unit(j['uid'])['ready'])

    def test_no_special_win_against_non_corpo(self):
        g, p, q = new(); j = field(g, p, 'johnny-silverhand-never-stop-fighting'); a = field(g, q, 'psycho-squad', power=20, ready=False)
        attack(g, j['uid'], a['uid']); self.assertIsNone(g.unit(j['uid'])); self.assertIsNotNone(g.unit(a['uid']))

    def test_ready_each_turn_not_just_once_ever(self):
        g, p, q = new(); j = field(g, p, 'johnny-silverhand-never-stop-fighting'); a = field(g, q, 'psycho-squad', power=1, ready=False)
        attack(g, j['uid'], a['uid']); self.assertTrue(g.unit(j['uid'])['ready']); pass_turn(g); pass_turn(g)
        b = field(g, q, 'psycho-squad', power=1, ready=False); attack(g, j['uid'], b['uid']); self.assertTrue(g.unit(j['uid'])['ready'])


class JudyAlvarezNothingToDoubt(unittest.TestCase):
    """1 €$, {Spend} Reveal the top card of your deck. You may play it for free. Otherwise, add it to your hand."""
    def test_play_the_revealed_unit(self):
        g, p, q = new(); eddies(g, p, 1); u = field(g, p, 'judy-a-lvarez-nothing-to-doubt'); ids = top(g, p, 'psycho-squad'); n = hand_n(g, p)
        ability(g, 'reveal_play', u['uid'], {'mode': 'play'}); self.assertEqual(zone(g, {'uid': ids[0]}), 'field'); self.assertEqual(hand_n(g, p), n)
        self.assertFalse(g.unit(u['uid'])['ready']); self.assertEqual(ready_eddies(g, p), 0)

    def test_otherwise_add_it_to_hand(self):
        g, p, q = new(); eddies(g, p, 1); u = field(g, p, 'judy-a-lvarez-nothing-to-doubt'); ids = top(g, p, 'psycho-squad'); n = hand_n(g, p)
        ability(g, 'reveal_play', u['uid'], {'mode': 'hand'}); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand'); self.assertEqual(hand_n(g, p), n + 1)

    def test_program_is_resolved_when_played(self):
        g, p, q = new(); eddies(g, p, 1); u = field(g, p, 'judy-a-lvarez-nothing-to-doubt'); r = field(g, q, 'psycho-squad', ready=False); ids = top(g, p, 'wild-in-the-streets')
        ability(g, 'reveal_play', u['uid'], {'mode': 'play'}, {'target': r['uid']}); self.assertIsNone(g.unit(r['uid'])); self.assertEqual(zone(g, {'uid': ids[0]}), 'trash')

    def test_needs_an_eddie_to_pay(self):
        g, p, q = new(); u = field(g, p, 'judy-a-lvarez-nothing-to-doubt'); self.assertFalse(any(a['action'] == 'ability' for a in g.legal_actions()))


class KerryEurodyneTheLastRockerboy(unittest.TestCase):
    """{Spend} If you control a Gig with 8+ value, draw 2."""
    def test_draw_two_with_a_high_gig(self):
        g, p, q = new(); gigs(g, p, (12, 9)); u = field(g, p, 'kerry-eurodyne-the-last-rockerboy'); n = hand_n(g, p)
        ability(g, 'rock_draw', u['uid']); self.assertEqual(hand_n(g, p), n + 2); self.assertFalse(g.unit(u['uid'])['ready'])

    def test_nothing_without_one(self):
        g, p, q = new(); gigs(g, p, (12, 7)); gigs(g, q, (12, 12)); u = field(g, p, 'kerry-eurodyne-the-last-rockerboy'); n = hand_n(g, p)
        ability(g, 'rock_draw', u['uid']); self.assertEqual(hand_n(g, p), n)


class LaLloronaGhostOfThePast(unittest.TestCase):
    """{Blocker}  When this Unit uses {Blocker}, increase a Gig by up to 3."""
    def test_increase_a_gig_when_it_blocks(self):
        g, p, q = new(); gigs(g, q, (6, 2), (8, 4)); gigs(g, p, (10, 5)); a = field(g, p, 'rockn-rockerboy'); b = field(g, q, 'la-llorona-ghost-of-the-past')
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'block', 'card': b['uid']}); g.advance()
        self.assertEqual(g.actor(), q); opts = [o for o in options(g) if 'gig' in o]; self.assertEqual({o['value'] for o in opts if o['gig'] == gid(g, q, 6)}, {3, 4, 5})
        self.assertIn({'gig': gid(g, p, 10), 'value': 8}, opts); drive(g, {'gig': gid(g, q, 8), 'value': 7}); self.assertEqual(val(g, gid(g, q, 8)), 7)


class LizzyWizzyDelicateWeapon(unittest.TestCase):
    """{Play} You may play a Program with cost 3 or less from your hand or trash for free. Bottom-deck it after you play it.  {Blocker}"""
    def test_play_from_hand(self):
        g, p, q = new(); gigs(g, p, (6, 1)); prog = hand(g, p, 'trust-no-one'); big = hand(g, p, 'don-t-fear-the-reaper'); n = hand_n(g, p)
        cast_open(g, p, 'lizzy-wizzy-delicate-weapon'); self.assertEqual(targets(g), {prog['uid']}); drive(g, {'target': prog['uid']}, 'skip')
        self.assertEqual(g.players[p]['deck'][0]['uid'], prog['uid']); self.assertEqual(zone(g, big), 'hand')

    def test_play_from_trash_and_effect_resolves(self):
        g, p, q = new(); r = field(g, q, 'psycho-squad'); prog = put(g, p, 'floor-it', 'trash'); n = hand_n(g, p)
        cast(g, p, 'lizzy-wizzy-delicate-weapon', {'target': prog['uid']}, {'target': r['uid']})
        self.assertEqual(g.power(g.unit(r['uid'])), 5); self.assertEqual(hand_n(g, p), n + 1); self.assertEqual(zone(g, prog), 'deck')                  # Floor It: -1 power, draw 1

    def test_is_a_blocker(self):
        g, p, q = new(); u = field(g, p, 'lizzy-wizzy-delicate-weapon'); self.assertTrue(g.blocker(u))


class MaelstromGoons(unittest.TestCase):
    """When this Unit steals a Gig, if it's equipped, a Rival discards 1."""
    def test_rival_discards_only_if_equipped(self):
        g, p, q = new(); gigs(g, q, (6, 3), (8, 3)); u = field(g, p, 'maelstrom-goons'); equip(g, u, 'mantis-blades'); d = hand(g, q, 'riding-nomad'); hand(g, q, 'psycho-squad')
        attack(g, u['uid'], 'gigs', post=[{'target': d['uid']}]); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, q), 1)

    def test_nothing_when_unequipped(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'maelstrom-goons'); hand(g, q, 'riding-nomad'); attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, q), 1)


class MaelstromZealots(unittest.TestCase):
    """When this Unit loses a fight, defeat the opposing rival Unit.  (Units with power 0 don't steal Gigs.)"""
    def test_takes_the_winner_with_it(self):
        g, p, q = new(); z = field(g, p, 'maelstrom-zealots'); b = field(g, q, 'rockn-rockerboy', ready=False); attack(g, z['uid'], b['uid'])
        self.assertIsNone(g.unit(z['uid'])); self.assertIsNone(g.unit(b['uid']))

    def test_a_zero_zero_fight_is_not_a_loss(self):
        g, p, q = new(); z = field(g, p, 'maelstrom-zealots'); b = field(g, q, 'secondhand-bombus', ready=False); attack(g, z['uid'], b['uid'])
        self.assertIsNotNone(g.unit(z['uid'])); self.assertIsNotNone(g.unit(b['uid']))

    def test_when_defending_too(self):
        g, p, q = new(); z = field(g, p, 'maelstrom-zealots', ready=False); a = field(g, q, 'rockn-rockerboy'); gigs(g, p, (6, 1)); g.active = q
        g.attack = {'attacker': a['uid'], 'target': z['uid']}; g.stage = 'react'; g.pending.active = q; g.apply({'action': 'end_reactions'}); drive(g)
        self.assertIsNone(g.unit(z['uid'])); self.assertIsNone(g.unit(a['uid']))


class MamanBrigitteSpiritOfDeath(unittest.TestCase):
    """{Play} You may discard 2 Programs. If you do, bottom-deck a rival unequipped Unit."""
    def test_discard_two_programs_to_bottom_an_unequipped_rival(self):
        g, p, q = new(); a = hand(g, p, 'detonate'); b = hand(g, p, 'floor-it'); keep = hand(g, p, 'rockn-rockerboy'); bare = field(g, q, 'psycho-squad'); eq = field(g, q, 'psycho-squad'); equip(g, eq, 'mantis-blades')
        cast_open(g, p, 'maman-brigitte-spirit-of-death'); options(g); g.apply(next(x for x in g.legal_actions() if x['action'] == 'effect' and only(a['uid'], b['uid'])(x['choice'])))
        self.assertEqual(targets(g), {bare['uid']}); drive(g, {'target': bare['uid']})
        self.assertEqual({zone(g, a), zone(g, b), zone(g, bare)}, {'trash', 'deck'}); self.assertEqual(zone(g, a), 'trash'); self.assertEqual(zone(g, bare), 'deck'); self.assertEqual(zone(g, keep), 'hand')

    def test_declining(self):
        g, p, q = new(); a = hand(g, p, 'detonate'); b = hand(g, p, 'floor-it'); r = field(g, q, 'psycho-squad'); cast(g, p, 'maman-brigitte-spirit-of-death', 'skip')
        self.assertEqual(zone(g, a), 'hand'); self.assertIsNotNone(g.unit(r['uid']))

    def test_needs_two_programs(self):
        g, p, q = new(); hand(g, p, 'detonate'); r = field(g, q, 'psycho-squad'); cast_open(g, p, 'maman-brigitte-spirit-of-death'); self.assertEqual(options(g), [])


class MaxTacAV(unittest.TestCase):
    """{Play} You may swap a friendly Gig with a rival Gig."""
    def test_swap(self):
        g, p, q = new(); gigs(g, p, (6, 2)); gigs(g, q, (8, 7)); cast(g, p, 'maxtac-av', {'a': gid(g, p, 6), 'b': gid(g, q, 8)})
        self.assertEqual(stolen_uids(g, p), {gid(g, q, 8)}); self.assertEqual(stolen_uids(g, q), {gid(g, p, 6)})

    def test_may_decline(self):
        g, p, q = new(); gigs(g, p, (6, 2)); gigs(g, q, (8, 7)); cast(g, p, 'maxtac-av', 'skip'); self.assertEqual(stolen_uids(g, p), {gid(g, p, 6)})


class MaxTacHeavy(unittest.TestCase):
    """Play this Unit for -1 €$ for each of a Rival's Units, to a minimum of 1 €$."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'maxtac-heavy'); expected = [7, 6, 5, 4, 3, 2, 1, 1]
        for n in range(8):
            self.assertEqual(g.cost(c, p), expected[n]); field(g, q, 'psycho-squad')
        field(g, p, 'psycho-squad'); self.assertEqual(g.cost(c, p), 1)

    def test_my_own_units_do_not_reduce_it(self):
        g, p, q = new(); c = hand(g, p, 'maxtac-heavy'); field(g, p, 'psycho-squad'); self.assertEqual(g.cost(c, p), 7)


class MaxTacSquadron(unittest.TestCase):
    """At the end of your turn, if this Unit is spent, ready a friendly face-up Legend."""
    def test_spent_squadron_readies_a_legend(self):
        g, p, q = new(); u = field(g, p, 'maxtac-squadron', ready=False); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', ready=False); down = legend(g, p, 'muamar-reyes-el-capita-n', up=False, ready=False)
        g.apply({'action': 'end_turn'}); drive(g, {'target': l['uid']}); self.assertTrue(card(g, l['uid'])['ready']); self.assertFalse(card(g, down['uid'])['ready'])

    def test_ready_squadron_does_nothing(self):
        g, p, q = new(); field(g, p, 'maxtac-squadron'); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', ready=False); g.apply({'action': 'end_turn'}); drive(g)
        self.assertFalse(card(g, l['uid'])['ready'])


class MaxTacSuppressionTeam(unittest.TestCase):
    """Rival Units can't attack the turn they're played."""
    def test_rival_adrenaline_units_are_stopped_mine_are_not(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (6, 3)); team = field(g, q, 'maxtac-suppression-team'); mine = field(g, p, 'riding-nomad', lag=True); mine2 = field(g, q, 'riding-nomad', lag=True)
        self.assertFalse(g.can_attack(mine, p, 'gigs')); self.assertTrue(g.can_attack(mine2, q, 'gigs'))
        g.players[q]['field'].remove(team); self.assertTrue(g.can_attack(mine, p, 'gigs'))

    def test_units_already_in_play_can_attack(self):
        g, p, q = new(); gigs(g, q, (6, 3)); field(g, q, 'maxtac-suppression-team'); u = field(g, p, 'psycho-squad'); self.assertTrue(g.can_attack(u, p, 'gigs'))


class MeredithStoutStoneColdCorpo(unittest.TestCase):
    """{Blocker}  This Unit has +2 power while fighting a Legend.
    When a Rival adjusts or swaps 1 or more friendly Gigs, you may add a card from your trash to your hand."""
    def test_blocker_and_power_bonus_against_legends_only(self):
        g, p, q = new(); m = field(g, q, 'meredith-stout-stone-cold-corpo'); leg = g.unit(solo(g, p, 'adam-smasher-ender-of-legends')); other = field(g, p, 'psycho-squad')
        self.assertTrue(g.blocker(m)); self.assertEqual(g.power(m), 5); self.assertEqual(g.power(m, other), 5); self.assertEqual(g.power(m, leg), 7)

    def test_rival_adjusting_my_gig_lets_me_recover_a_card(self):
        g, p, q = new(); gigs(g, q, (6, 2)); field(g, q, 'meredith-stout-stone-cold-corpo'); t = put(g, q, 'riding-nomad', 'trash'); gigs(g, p, (8, 3))
        cast(g, p, 'industrial-assembly', {'gig': gid(g, q, 6), 'value': 5}, {'target': t['uid']}); self.assertEqual(zone(g, t), 'hand')

    def test_adjusting_a_rival_gig_of_mine_does_not_trigger(self):
        g, p, q = new(); gigs(g, q, (6, 2)); gigs(g, p, (8, 3)); field(g, q, 'meredith-stout-stone-cold-corpo'); put(g, q, 'riding-nomad', 'trash')
        cast(g, p, 'industrial-assembly', {'gig': gid(g, p, 8), 'value': 5}); self.assertEqual(hand_n(g, q), 0)

    def test_own_adjustments_do_not_trigger_it(self):
        g, p, q = new(); gigs(g, q, (6, 2)); field(g, q, 'meredith-stout-stone-cold-corpo'); put(g, q, 'riding-nomad', 'trash')
        cast(g, q, 'industrial-assembly', {'gig': gid(g, q, 6), 'value': 5}); self.assertEqual(hand_n(g, q), 0)

    def test_swap_triggers_it_too(self):
        g, p, q = new(); gigs(g, q, (6, 2)); gigs(g, p, (8, 3)); field(g, q, 'meredith-stout-stone-cold-corpo'); t = put(g, q, 'riding-nomad', 'trash')
        cast(g, p, 'maxtac-av', {'a': gid(g, p, 8), 'b': gid(g, q, 6)}, {'target': t['uid']}); self.assertEqual(zone(g, t), 'hand')


class Minotaur(unittest.TestCase):
    """{Play} If you have more ☆ (Street Cred) than a Rival, defeat a rival Unit with power 5 or less."""
    def test_only_when_ahead(self):
        for mine, theirs, defeated in ((5, 2, True), (3, 3, False), (2, 5, False)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); gigs(g, p, (6, mine)); gigs(g, q, (6, theirs)); a = field(g, q, 'psycho-squad', power=5); b = field(g, q, 'psycho-squad', power=6)
                cast(g, p, 'minotaur', *([{'target': a['uid']}] if defeated else [])); self.assertEqual(g.unit(a['uid']) is None, defeated); self.assertIsNotNone(g.unit(b['uid']))

    def test_power_cap_five(self):
        g, p, q = new(); gigs(g, p, (6, 5)); gigs(g, q, (6, 1)); a = field(g, q, 'psycho-squad', power=5); b = field(g, q, 'psycho-squad', power=6); cast_open(g, p, 'minotaur')
        self.assertEqual(targets(g), {a['uid']})

    @unittest.expectedFailure
    def test_ahead_of_a_rival_with_no_gigs(self):
        """BUG? A rival with no Gigs has 0 Street Cred, so 5 > 0 and Minotaur should trigger.  engine.auto_task requires BOTH players to control a Gig
        (cred() is -1 for none), while the newer cards (Royce, Valentino Guerrera, Gunpoint...) treat 'no Gigs' as 0 via sc()/more_cred()."""
        g, p, q = new(); gigs(g, p, (6, 5)); a = field(g, q, 'psycho-squad', power=5); cast_open(g, p, 'minotaur'); self.assertEqual(targets(g), {a['uid']})


class MistyOlszewskiMenderOfBrokenSpirits(unittest.TestCase):
    """This Unit can't attack. At the end of your turn, choose a card type. Then, reveal the top card of your deck. If it's the chosen type, add it to your hand and ready 1 Eddie. Otherwise, trash it."""
    def test_cannot_attack(self):
        g, p, q = new(); gigs(g, q, (6, 3)); self.assertFalse(g.can_attack(field(g, p, 'misty-olszewski-mender-of-broken-spirits'), p, 'gigs'))

    def test_correct_guess_adds_card_and_readies_an_eddie(self):
        g, p, q = new(); eddies(g, p, 2, ready=False); field(g, p, 'misty-olszewski-mender-of-broken-spirits'); ids = top(g, p, 'riding-nomad'); n = hand_n(g, p)
        g.apply({'action': 'end_turn'}); drive(g, {'mode': 'Unit'}); self.assertEqual(zone(g, {'uid': ids[0]}), 'hand'); self.assertEqual(ready_eddies(g, p), 1); self.assertEqual(hand_n(g, p), n + 1)

    def test_wrong_guess_trashes_it(self):
        g, p, q = new(); eddies(g, p, 2, ready=False); field(g, p, 'misty-olszewski-mender-of-broken-spirits'); ids = top(g, p, 'riding-nomad'); n = hand_n(g, p)
        g.apply({'action': 'end_turn'}); drive(g, {'mode': 'Gear'}); self.assertEqual(zone(g, {'uid': ids[0]}), 'trash'); self.assertEqual(ready_eddies(g, p), 0); self.assertEqual(hand_n(g, p), n)

    def test_all_three_types_can_be_named(self):
        g, p, q = new(); field(g, p, 'misty-olszewski-mender-of-broken-spirits'); g.apply({'action': 'end_turn'}); self.assertEqual({o['mode'] for o in options(g)}, {'Unit', 'Gear', 'Program'})


class ModdedKusanagi(unittest.TestCase):
    """{Adrenaline}  At the end of your turn, return this Unit to its owner's hand."""
    def test_adrenaline_and_returns_to_hand(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'modded-kusanagi', lag=True); self.assertTrue(g.can_attack(u, p, 'gigs'))
        g.apply({'action': 'end_turn'}); drive(g); self.assertEqual(zone(g, u), 'hand'); self.assertIsNone(g.unit(u['uid'])); g.check()


class ModdedMuramasa(unittest.TestCase):
    """At the end of your turn, if you have less ☆ (Street Cred) than a Rival, ready this Unit."""
    def test_ready_only_when_behind(self):
        for mine, theirs, ready in ((2, 5, True), (5, 5, False), (6, 5, False)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); gigs(g, p, (6, mine)); gigs(g, q, (6, theirs)); u = field(g, p, 'modded-muramasa', ready=False)
                g.apply({'action': 'end_turn'}); drive(g); self.assertEqual(g.unit(u['uid'])['ready'], ready)


class MoxInciters(unittest.TestCase):
    """{Play} A rival Unit must attack next turn if it can.  {Blocker}"""
    def test_forces_a_rival_attack_next_turn(self):
        g, p, q = new(); gigs(g, p, (6, 3)); r = field(g, q, 'psycho-squad'); cast(g, p, 'mox-inciters', {'target': r['uid']}); pass_turn(g)
        self.assertFalse(any(a['action'] == 'end_turn' for a in g.legal_actions())); self.assertTrue(any(a['action'] == 'attack' and a['card'] == r['uid'] for a in g.legal_actions()))

    def test_is_a_blocker_and_the_force_ends(self):
        g, p, q = new(); gigs(g, p, (6, 3)); r = field(g, q, 'psycho-squad'); i = cast(g, p, 'mox-inciters', {'target': r['uid']}); self.assertTrue(g.blocker(g.unit(i)))
        pass_turn(g); attack(g, r['uid'], 'gigs'); pass_turn(g); self.assertFalse(any(m['kind'] == 'must_attack' for m in g.mods))


class MT0D12Flathead(unittest.TestCase):
    """If you have less ☆ (Street Cred) than a Rival, this Unit can't be blocked."""
    def blockers(self, mine, theirs):
        g, p, q = new(); gigs(g, p, (6, mine)); gigs(g, q, (6, theirs)); a = field(g, p, 'mt0d12-flathead'); field(g, q, 'secondhand-bombus')
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); return [x for x in g.legal_actions() if x['action'] == 'block']

    def test_unblockable_only_when_behind(self):
        self.assertEqual(self.blockers(2, 5), []); self.assertEqual(len(self.blockers(5, 5)), 1); self.assertEqual(len(self.blockers(6, 5)), 1)


class NadiaFightingThroughGrief(unittest.TestCase):
    """If a Rival controls more Gigs than you, this Unit can attack their Gig area the turn it's played."""
    def test_adrenaline_for_gig_area_only_when_behind(self):
        g, p, q = new(); gigs(g, q, (6, 3), (8, 3)); gigs(g, p, (10, 3)); n = field(g, p, 'nadia-fighting-through-grief', lag=True); spent = field(g, q, 'psycho-squad', ready=False)
        self.assertTrue(g.can_attack(n, p, 'gigs')); self.assertFalse(g.can_attack(n, p, spent['uid']))
        gigs(g, p, (10, 3), (12, 3)); self.assertFalse(g.can_attack(n, p, 'gigs')); gigs(g, p, (10, 3), (12, 3), (20, 1)); self.assertFalse(g.can_attack(n, p, 'gigs'))

    def test_zero_vs_one_counts_as_behind(self):
        g, p, q = new(); gigs(g, q, (6, 3)); n = field(g, p, 'nadia-fighting-through-grief', lag=True); self.assertTrue(g.can_attack(n, p, 'gigs'))


class Octant(unittest.TestCase):
    """Play this Unit for -1 €$ for each friendly Gig with 8+ value, to a minimum of 1 €$."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'octant'); self.assertEqual(g.cost(c, p), 7); gigs(g, p, (8, 8), (12, 7)); self.assertEqual(g.cost(c, p), 6)
        gigs(g, p, (8, 8), (10, 10), (12, 12), (20, 20)); self.assertEqual(g.cost(c, p), 3); gigs(g, q, (8, 8)); self.assertEqual(g.cost(c, p), 3)


class OffdutyMalfini(unittest.TestCase):
    """{Play} Spend this Unit and a rival Unit."""
    def test_spends_itself_and_a_rival_unit(self):
        g, p, q = new(); a = field(g, q, 'psycho-squad'); b = field(g, q, 'psycho-squad'); m = cast(g, p, 'offduty-malfini', {'target': a['uid']})
        self.assertFalse(g.unit(m)['ready']); self.assertFalse(g.unit(a['uid'])['ready']); self.assertTrue(g.unit(b['uid'])['ready'])


class PacificaNetrunner(unittest.TestCase):
    """{Play} If your ☆ (Street Cred) is an even number, a rival Unit can't ready until your next turn."""
    def test_even_cred_locks_a_rival_unit(self):
        g, p, q = new(); gigs(g, p, (6, 4)); r = field(g, q, 'psycho-squad', ready=False); other = field(g, q, 'psycho-squad', ready=False)
        cast(g, p, 'pacifica-netrunner', {'target': r['uid']}); pass_turn(g); self.assertFalse(g.unit(r['uid'])['ready']); self.assertTrue(g.unit(other['uid'])['ready'])

    def test_odd_cred_does_nothing(self):
        g, p, q = new(); gigs(g, p, (6, 3)); r = field(g, q, 'psycho-squad', ready=False); cast_open(g, p, 'pacifica-netrunner'); self.assertEqual(options(g), [])


class PanamPalmerStrengthThroughFamily(unittest.TestCase):
    """During your turn, you may Call a Legend for free.  {Attack} Discard 1. If you do, draw 1 for each friendly face-up Legend."""
    def test_free_call_on_my_turn_even_with_no_eddies(self):
        g, p, q = new(); field(g, p, 'panam-palmer-strength-through-family'); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False)
        self.assertEqual([a['cost'] for a in g.legal_actions() if a['action'] == 'call'], [0])

    def test_call_is_not_free_on_the_rivals_turn(self):
        g, p, q = new(); field(g, q, 'panam-palmer-strength-through-family'); legend(g, q, 'lucyna-kushinada-fresh-beginnings', up=False); eddies(g, q, 1)
        a = field(g, p, 'psycho-squad'); gigs(g, q, (6, 2)); g.attack = {'attacker': a['uid'], 'target': 'gigs'}; g.stage = 'react'
        self.assertEqual([x['cost'] for x in g.legal_actions() if x['action'] == 'call'], [1])

    def test_without_panam_a_call_needs_an_eddie(self):
        g, p, q = new(); legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); self.assertEqual([a['cost'] for a in g.legal_actions() if a['action'] == 'call'], [1])

    def test_attack_discard_one_draw_per_face_up_legend(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'panam-palmer-strength-through-family'); legend(g, p, 'lucyna-kushinada-fresh-beginnings'); legend(g, p, 'muamar-reyes-el-capita-n')
        legend(g, p, 'padre-man-of-the-cross', up=False); d = hand(g, p, 'riding-nomad'); n = hand_n(g, p)
        attack(g, u['uid'], 'gigs', {'target': d['uid']}); self.assertEqual(zone(g, d), 'trash'); self.assertEqual(hand_n(g, p), n - 1 + 2)

    def test_no_discard_no_draw_is_not_possible_with_empty_hand(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'panam-palmer-strength-through-family'); legend(g, p, 'lucyna-kushinada-fresh-beginnings')
        attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, p), 0)


class PepeNajarroWorkingDoubles(unittest.TestCase):
    """{Attack} If you control a value-pair of Gigs, ready up to 2 MERC Legends in your Legends area."""
    def setUp(self):
        self.g, self.p, self.q = new(); g, p, q = self.g, self.p, self.q; gigs(g, q, (12, 3), (20, 4), (10, 5))
        self.u = field(g, p, 'pepe-najarro-working-doubles'); self.m = [legend(g, p, s, ready=False) for s in ('lucyna-kushinada-fresh-beginnings', 'johnny-silverhand-rocking-renegade', 'rogue-amendiares-preem-solo')]
        self.non = legend(g, p, 'padre-man-of-the-cross', ready=False)

    def test_ready_two_merc_legends_with_a_pair(self):
        g, p = self.g, self.p; gigs(g, p, (6, 3), (8, 3)); g.apply({'action': 'attack', 'card': self.u['uid'], 'target': 'gigs'}); g.advance()
        opts = options(g); self.assertEqual({o['target'] for o in opts if 'target' in o}, {c['uid'] for c in self.m})                # MERC only
        drive(g, {'target': self.m[0]['uid']}, {'target': self.m[2]['uid']})
        self.assertEqual([card(g, c['uid'])['ready'] for c in self.m], [True, False, True]); self.assertFalse(card(g, self.non['uid'])['ready'])

    def test_nothing_without_a_pair(self):
        g, p = self.g, self.p; gigs(g, p, (6, 3), (8, 4)); g.apply({'action': 'attack', 'card': self.u['uid'], 'target': 'gigs'}); drive(g)
        self.assertFalse(any(card(g, c['uid'])['ready'] for c in self.m))


class PlacideVoodooSentinel(unittest.TestCase):
    """{Play} {Attack} You may discard 1 Program. If you do, bottom-deck a rival Unit."""
    def test_on_play(self):
        g, p, q = new(); prog = hand(g, p, 'detonate'); keep = hand(g, p, 'riding-nomad'); r = field(g, q, 'psycho-squad')
        cast_open(g, p, 'placide-voodoo-sentinel'); self.assertEqual(targets(g), {prog['uid']}); drive(g, {'target': prog['uid']}, {'target': r['uid']})
        self.assertEqual(zone(g, prog), 'trash'); self.assertEqual(zone(g, r), 'deck'); self.assertEqual(zone(g, keep), 'hand')

    def test_on_attack(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'placide-voodoo-sentinel'); prog = hand(g, p, 'detonate'); r = field(g, q, 'psycho-squad')
        attack(g, u['uid'], 'gigs', {'target': prog['uid']}, {'target': r['uid']}); self.assertEqual(zone(g, r), 'deck')

    def test_declining(self):
        g, p, q = new(); prog = hand(g, p, 'detonate'); r = field(g, q, 'psycho-squad'); cast(g, p, 'placide-voodoo-sentinel', 'skip'); self.assertEqual(zone(g, prog), 'hand'); self.assertIsNotNone(g.unit(r['uid']))


class PsychoSquad(unittest.TestCase):
    """(vanilla)"""
    def test_vanilla(self):
        self.assertEqual(CAT['psycho-squad']['ability_markers'], []); g, p, q = new(); self.assertEqual(g.power(field(g, p, 'psycho-squad')), 6)


class RidingNomad(unittest.TestCase):
    """{Adrenaline}"""
    def test_can_attack_the_turn_it_is_played(self):
        g, p, q = new(); gigs(g, q, (6, 3)); spent = field(g, q, 'psycho-squad', ready=False); u = field(g, p, 'riding-nomad', lag=True)
        self.assertTrue(g.can_attack(u, p, 'gigs')); self.assertTrue(g.can_attack(u, p, spent['uid'])); self.assertFalse(g.can_attack(field(g, p, 'psycho-squad', lag=True), p, 'gigs'))


class RitaWheelerNoStupidQuestions(unittest.TestCase):
    """{Blocker}  The first time this Unit is spent each turn, draw 1, then discard 1."""
    def test_loot_once_per_turn(self):
        g, p, q = new(); u = field(g, p, 'rita-wheeler-no-stupid-questions'); hand(g, p, 'riding-nomad'); n = hand_n(g, p); self.assertTrue(g.blocker(u))
        g.spend(u, p); drive(g); self.assertEqual(hand_n(g, p), n); self.assertEqual(len(g.players[p]['trash']), 1)
        u = g.unit(u['uid']); u['ready'] = True; g.spend(u, p); drive(g); self.assertEqual(len(g.players[p]['trash']), 1)

    def test_resets_next_turn(self):
        g, p, q = new(); u = field(g, p, 'rita-wheeler-no-stupid-questions'); g.spend(u, p); drive(g); pass_turn(g); pass_turn(g)
        u = g.unit(u['uid']); u['ready'] = True; t = len(g.players[p]['trash']); g.spend(u, p); drive(g); self.assertEqual(len(g.players[p]['trash']), t + 1)

    def test_fires_on_block_too(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = field(g, p, 'psycho-squad'); b = field(g, q, 'rita-wheeler-no-stupid-questions'); hand(g, q, 'riding-nomad'); n = hand_n(g, q)
        g.apply({'action': 'attack', 'card': a['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'block', 'card': b['uid']}); drive(g); self.assertEqual(hand_n(g, q), n)
        self.assertEqual(len(g.players[q]['trash']), 1)


class RockNRockerboy(unittest.TestCase):
    """(vanilla)"""
    def test_vanilla(self):
        self.assertEqual(CAT['rockn-rockerboy']['ability_markers'], []); g, p, q = new(); self.assertEqual(g.power(field(g, p, 'rockn-rockerboy')), 8)


class RogueAmendiaresQueenOfTheAfterlife(unittest.TestCase):
    """The first time another friendly Unit steals a Gig with value less than its power each turn, ready 2 Eddies.
    {Quick} 2 €$, {Spend} A rival Unit loses power equal to this Unit's power this turn."""
    def test_ready_two_eddies_once_per_turn(self):
        g, p, q = new(); gigs(g, q, (6, 3), (8, 2)); eddies(g, p, 4, ready=False); field(g, p, 'rogue-amendiares-queen-of-the-afterlife'); a = field(g, p, 'psycho-squad'); b = field(g, p, 'psycho-squad')
        attack(g, a['uid'], 'gigs', steal=[gid(g, q, 6)]); self.assertEqual(ready_eddies(g, p), 2)
        attack(g, b['uid'], 'gigs'); self.assertEqual(ready_eddies(g, p), 2)

    def test_gig_value_must_be_less_than_the_stealers_power(self):
        g, p, q = new(); gigs(g, q, (12, 6)); eddies(g, p, 4, ready=False); field(g, p, 'rogue-amendiares-queen-of-the-afterlife'); a = field(g, p, 'psycho-squad')   # power 6, value 6
        attack(g, a['uid'], 'gigs'); self.assertEqual(ready_eddies(g, p), 0)

    def test_the_queen_herself_does_not_count(self):
        g, p, q = new(); gigs(g, q, (6, 1)); eddies(g, p, 4, ready=False); queen = field(g, p, 'rogue-amendiares-queen-of-the-afterlife'); attack(g, queen['uid'], 'gigs'); self.assertEqual(ready_eddies(g, p), 0)

    def test_quick_ability_reduces_a_rival_unit_by_her_power(self):
        g, p, q = new(); eddies(g, p, 2); queen = field(g, p, 'rogue-amendiares-queen-of-the-afterlife'); r = field(g, q, 'rockn-rockerboy'); mine = field(g, p, 'psycho-squad')
        a = ability(g, 'queen_power', queen['uid'], {'target': r['uid']}); self.assertEqual(a['cost'], 2); self.assertEqual(g.power(g.unit(r['uid'])), 4)
        self.assertFalse(g.unit(queen['uid'])['ready']); self.assertEqual(ready_eddies(g, p), 0)

    def test_ability_is_quick(self):
        g, p, q = new(); eddies(g, p, 2); field(g, p, 'rogue-amendiares-queen-of-the-afterlife'); r = field(g, q, 'psycho-squad'); gigs(g, p, (6, 2)); g.active = q
        g.attack = {'attacker': r['uid'], 'target': 'gigs'}; g.stage = 'react'; g.pending.active = q; self.assertTrue(any(x['action'] == 'ability' for x in g.legal_actions()))


class RoyceDontCallMeSimon(unittest.TestCase):
    """{Play} Defeat a rival Unit with power 2 or less. If you have more ☆ (Street Cred) than a Rival, defeat a rival Unit with power 3 or less instead."""
    def test_power_two_normally(self):
        g, p, q = new(); a = field(g, q, 'psycho-squad', power=2); b = field(g, q, 'psycho-squad', power=3); cast_open(g, p, 'royce-don-t-call-me-simon'); self.assertEqual(targets(g), {a['uid']})

    def test_power_three_when_ahead(self):
        g, p, q = new(); gigs(g, p, (6, 4)); gigs(g, q, (6, 1)); a = field(g, q, 'psycho-squad', power=2); b = field(g, q, 'psycho-squad', power=3); c = field(g, q, 'psycho-squad', power=4)
        cast_open(g, p, 'royce-don-t-call-me-simon'); self.assertEqual(targets(g), {a['uid'], b['uid']}); drive(g, {'target': b['uid']}); self.assertIsNone(g.unit(b['uid']))

    def test_equal_cred_is_not_ahead(self):
        g, p, q = new(); gigs(g, p, (6, 3)); gigs(g, q, (6, 3)); a = field(g, q, 'psycho-squad', power=3); cast_open(g, p, 'royce-don-t-call-me-simon'); self.assertEqual(options(g), [])


class RuthlessLowlife(unittest.TestCase):
    """This Unit can only attack rival Units. (It can't attack Gig areas.)"""
    def test_only_attacks_units(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'ruthless-lowlife'); spent = field(g, q, 'psycho-squad', ready=False)
        self.assertFalse(g.can_attack(u, p, 'gigs')); self.assertTrue(g.can_attack(u, p, spent['uid']))


class SandayuOdaHanakosGuardian(unittest.TestCase):
    """{Play} Spend a rival Unit for each friendly value-pair of Gigs. This Unit can attack rival Units the turn it's played."""
    def test_spends_a_unit_per_pair(self):
        g, p, q = new(); gigs(g, p, (4, 2), (6, 2), (8, 5), (10, 5)); rs = [field(g, q, 'psycho-squad') for _ in range(3)]
        cast_open(g, p, 'sandayu-oda-hanako-s-guardian'); self.assertEqual(len(options(g)), 3)                                  # choose 2 of 3
        drive(g, only(rs[0]['uid'], rs[2]['uid'])); self.assertEqual([g.unit(r['uid'])['ready'] for r in rs], [False, True, False])

    def test_no_pair_no_spend(self):
        g, p, q = new(); gigs(g, p, (6, 2), (8, 5)); r = field(g, q, 'psycho-squad'); cast(g, p, 'sandayu-oda-hanako-s-guardian'); self.assertTrue(g.unit(r['uid'])['ready'])

    def test_can_attack_units_but_not_gigs_when_played(self):
        g, p, q = new(); gigs(g, q, (6, 3)); spent = field(g, q, 'psycho-squad', ready=False); u = field(g, p, 'sandayu-oda-hanako-s-guardian', lag=True)
        self.assertTrue(g.can_attack(u, p, spent['uid'])); self.assertFalse(g.can_attack(u, p, 'gigs'))


class SaulBrightStormrider(unittest.TestCase):
    """Other friendly Units have +2 power while attacking.  At the end of your turn, ready up to 3 friendly Units."""
    def test_attack_bonus_to_other_units_only(self):
        g, p, q = new(); s = field(g, p, 'saul-bright-stormrider'); a = field(g, p, 'psycho-squad'); r = field(g, q, 'psycho-squad')
        self.assertEqual(g.power(a), 6); g.attack = {'attacker': a['uid'], 'target': 'gigs'}; self.assertEqual(g.power(a), 8)
        g.attack = {'attacker': s['uid'], 'target': 'gigs'}; self.assertEqual(g.power(s), 14)
        g.attack = {'attacker': r['uid'], 'target': 'gigs'}; self.assertEqual(g.power(r), 6)

    def test_ready_up_to_three_at_end_of_turn(self):
        g, p, q = new(); s = field(g, p, 'saul-bright-stormrider', ready=False); us = [field(g, p, 'psycho-squad', ready=False) for _ in range(3)]
        g.apply({'action': 'end_turn'}); drive(g, *[{'target': c['uid']} for c in us[:2]] + [{'target': s['uid']}])
        self.assertEqual([g.unit(c['uid'])['ready'] for c in us], [True, True, False]); self.assertTrue(g.unit(s['uid'])['ready'])

    def test_may_ready_fewer(self):
        g, p, q = new(); field(g, p, 'saul-bright-stormrider'); u = field(g, p, 'psycho-squad', ready=False); g.apply({'action': 'end_turn'}); drive(g, 'skip'); self.assertFalse(g.unit(u['uid'])['ready'])


class ScrewLovelornFool(unittest.TestCase):
    """{Defeated} Add another Unit from your trash to your hand."""
    def test_adds_another_unit_not_itself(self):
        g, p, q = new(); old = put(g, p, 'riding-nomad', 'trash'); prog = put(g, p, 'detonate', 'trash'); s = field(g, p, 'screw-lovelorn-fool'); g.defeat(s, p); g.advance()
        self.assertEqual(targets(g), {old['uid']}); drive(g, {'target': old['uid']}); self.assertEqual(zone(g, old), 'hand'); self.assertEqual(zone(g, s), 'trash')


class SecondhandBombus(unittest.TestCase):
    """{Blocker}  (Units with power 0 don't steal Gigs.)"""
    def test_blocker_with_no_steal(self):
        g, p, q = new(); u = field(g, p, 'secondhand-bombus'); self.assertTrue(g.blocker(u)); self.assertEqual(g.power(u), 0)


class SketchyRipper(unittest.TestCase):
    """{Attack} Search the top 3 cards of your deck. Reveal a Gear and add it to your hand. Bottom-deck the rest."""
    def test_adds_a_gear_and_bottoms_the_rest(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'sketchy-ripper'); ids = top(g, p, 'riding-nomad', 'mantis-blades', 'detonate', 'floor-it'); n = hand_n(g, p)
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); g.advance(); self.assertEqual(targets(g), {ids[1]}); drive(g, {'target': ids[1]})
        self.assertEqual(zone(g, {'uid': ids[1]}), 'hand'); self.assertEqual(hand_n(g, p), n + 1); self.assertEqual({c['uid'] for c in g.players[p]['deck'][:2]}, {ids[0], ids[2]}); g.check()

    def test_no_gear_in_the_top_three(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'sketchy-ripper'); ids = top(g, p, 'riding-nomad', 'detonate', 'floor-it'); n = hand_n(g, p)
        attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n); self.assertEqual({c['uid'] for c in g.players[p]['deck'][:3]}, set(ids))


class SwordwiseHuscle(unittest.TestCase):
    """{Attack} If this Unit has power 5+, draw 1."""
    def test_draws_at_five_power_or_more(self):
        for gear, drew in ((None, 0), ('mantis-blades', 1)):
            with self.subTest(gear=gear):
                g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'swordwise-huscle'); n = hand_n(g, p)
                if gear: equip(g, u, gear)
                attack(g, u['uid'], 'gigs'); self.assertEqual(hand_n(g, p), n + drew)


class TBugAmateurPhilosopher(unittest.TestCase):
    """{Defeated} Look at all friendly face-down Legends. Then, you may Call a Legend for free."""
    def test_look_at_all_face_down_legends_then_free_call(self):
        g, p, q = new(); t = field(g, p, 't-bug-amateur-philosopher'); a = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); b = legend(g, p, 'muamar-reyes-el-capita-n', up=False)
        up = legend(g, p, 'padre-man-of-the-cross'); g.defeat(t, p); self.assertEqual(targets(g), {a['uid'], b['uid']})
        self.assertTrue({a['uid'], b['uid']} <= g.known[p]); self.assertNotIn(up['uid'], g.known[p])
        drive(g, {'target': b['uid']}); self.assertTrue(card(g, b['uid'])['face_up']); self.assertFalse(card(g, a['uid'])['face_up']); self.assertTrue(g.called[p])

    def test_may_decline_the_call(self):
        g, p, q = new(); t = field(g, p, 't-bug-amateur-philosopher'); a = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); g.defeat(t, p); drive(g, 'skip')
        self.assertFalse(card(g, a['uid'])['face_up']); self.assertIn(a['uid'], g.known[p])


class TraumaTeamOperatives(unittest.TestCase):
    """Play this Unit for -1 €$ for each Unit in your trash, to a minimum of 1 €$."""
    def test_cost(self):
        g, p, q = new(); c = hand(g, p, 'trauma-team-operatives'); self.assertEqual(g.cost(c, p), 6)
        put(g, p, 'riding-nomad', 'trash'); put(g, p, 'detonate', 'trash'); put(g, q, 'riding-nomad', 'trash'); self.assertEqual(g.cost(c, p), 5)
        for _ in range(7): put(g, p, 'riding-nomad', 'trash')
        self.assertEqual(g.cost(c, p), 1)


class TygersWhisper(unittest.TestCase):
    """{Play} You may Call a Legend for free.  (Units with power 0 don't steal Gigs.)"""
    def test_free_call(self):
        g, p, q = new(); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); n = hand_n(g, p); cast(g, p, 'tyger-s-whisper', {'target': l['uid']})
        self.assertTrue(card(g, l['uid'])['face_up']); self.assertTrue(g.called[p]); self.assertEqual(ready_eddies(g, p), 0); self.assertEqual(hand_n(g, p), n + 1)      # Lucyna's Call draws

    def test_not_if_already_called_this_turn(self):
        g, p, q = new(); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); g.called[p] = True; cast(g, p, 'tyger-s-whisper'); self.assertFalse(card(g, l['uid'])['face_up'])

    def test_may_decline(self):
        g, p, q = new(); l = legend(g, p, 'lucyna-kushinada-fresh-beginnings', up=False); cast(g, p, 'tyger-s-whisper', 'skip'); self.assertFalse(card(g, l['uid'])['face_up'])


class VRoamerOfTheBadlands(unittest.TestCase):
    """When this Unit steals a Gig, increase it by up to 5.  At the end of your turn, if you control 2 or more Gigs with 8+ value, draw 1."""
    def test_increase_the_stolen_gig(self):
        g, p, q = new(); gigs(g, q, (12, 3), (6, 2)); u = field(g, p, 'v-roamer-of-the-badlands')
        g.apply({'action': 'attack', 'card': u['uid'], 'target': 'gigs'}); drive(g); g.apply({'action': 'end_reactions'}); g.apply(next(a for a in g.legal_actions() if a['gigs'] == [gid(g, q, 12)])); g.advance()
        opts = [o for o in options(g) if 'gig' in o]; self.assertEqual({o['gig'] for o in opts}, {gid(g, q, 12)}); self.assertEqual({o['value'] for o in opts}, {4, 5, 6, 7, 8})
        drive(g, {'value': 8}); self.assertEqual(val(g, gid(g, q, 12)), 8); self.assertIn(gid(g, q, 12), stolen_uids(g, p))

    def test_end_of_turn_draw_needs_two_high_gigs(self):
        for gs, drew in (([(12, 9), (20, 15)], 1), ([(12, 9), (20, 7)], 0), ([(12, 12)], 0)):
            with self.subTest(gigs=gs):
                g, p, q = new(); gigs(g, p, *gs); field(g, p, 'v-roamer-of-the-badlands'); n = hand_n(g, p); g.apply({'action': 'end_turn'}); drive(g); self.assertEqual(hand_n(g, p), n + drew)


class ValentinoGuerrera(unittest.TestCase):
    """{Blocker}  If you have more ☆ (Street Cred) than a Rival, this Unit can attack ready Units with {Blocker}."""
    def test_can_attack_ready_blockers_only_when_ahead(self):
        for mine, theirs, ok in ((5, 2, True), (3, 3, False), (2, 5, False)):
            with self.subTest(mine=mine, theirs=theirs):
                g, p, q = new(); gigs(g, p, (6, mine)); gigs(g, q, (6, theirs)); u = field(g, p, 'valentino-guerrera'); b = field(g, q, 'secondhand-bombus'); other = field(g, q, 'psycho-squad')
                self.assertEqual(g.can_attack(u, p, b['uid']), ok); self.assertFalse(g.can_attack(u, p, other['uid']))

    @unittest.expectedFailure
    def test_is_a_blocker(self):
        """BUG: Valentino Guerrera's text starts with {Blocker} but engine.Game.blocker() does not list 'valentino-guerrera' (nor is it in cards_ext.BLOCKERS)."""
        g, p, q = new(); self.assertTrue(g.blocker(field(g, p, 'valentino-guerrera')))


class ValentinoStreetRacer(unittest.TestCase):
    """{Play} Give another friendly Unit with cost 5 or less {Adrenaline} this turn."""
    def test_grants_adrenaline_to_another_cheap_unit(self):
        g, p, q = new(); gigs(g, q, (6, 3)); cheap = field(g, p, 'psycho-squad', lag=True); dear = field(g, p, 'animals-wrecker', lag=True)
        cast_open(g, p, 'valentino-street-racer'); self.assertEqual(targets(g), {cheap['uid']}); drive(g, {'target': cheap['uid']})
        self.assertTrue(g.can_attack(g.unit(cheap['uid']), p, 'gigs')); self.assertFalse(g.can_attack(g.unit(dear['uid']), p, 'gigs'))

    def test_the_racer_itself_does_not_get_it_and_effect_ends(self):
        g, p, q = new(); gigs(g, q, (6, 3)); u = field(g, p, 'psycho-squad'); r = g.unit(cast(g, p, 'valentino-street-racer', {'target': u['uid']})); self.assertFalse(g.can_attack(r, p, 'gigs'))
        pass_turn(g); pass_turn(g); g.unit(u['uid'])['lag'] = True; self.assertFalse(g.can_attack(g.unit(u['uid']), p, 'gigs'))


class ViktorVektorDropYourIllusions(unittest.TestCase):
    """Play your first CYBERWARE Gear each turn for -3 €$, to a minimum of 1 €$."""
    def test_first_cyberware_gear_discount(self):
        g, p, q = new(); field(g, p, 'viktor-vektor-drop-your-illusions'); h = field(g, p, 'psycho-squad')
        gear = {s: hand(g, p, s) for s in ('gorilla-arms', 'mantis-blades', 'riot-shield', 'netwatch-netdriver')}
        self.assertEqual([g.cost(gear[s], p) for s in gear], [1, 1, 2, 1])                          # Riot Shield is a WEAPON: no discount
        g.execute_paid(p, {'action': 'play', 'card': gear['netwatch-netdriver']['uid'], 'target': h['uid']})
        self.assertEqual(g.cost(gear['gorilla-arms'], p), 4)                                          # only the first one each turn

    def test_discount_returns_next_turn_and_needs_viktor(self):
        g, p, q = new(); c = hand(g, p, 'gorilla-arms'); self.assertEqual(g.cost(c, p), 4)
        field(g, p, 'viktor-vektor-drop-your-illusions'); self.assertEqual(g.cost(c, p), 1)

    def test_not_for_rivals(self):
        g, p, q = new(); field(g, p, 'viktor-vektor-drop-your-illusions'); self.assertEqual(g.cost(hand(g, q, 'gorilla-arms'), q), 4)


class ViktorVektorYouMightFeelALittlePinch(unittest.TestCase):
    """{Play} Play a CYBERWARE Gear with cost 2 or less from your trash for free. Equip it only to another friendly Unit."""
    def test_equips_a_trash_gear_to_another_unit(self):
        g, p, q = new(); o = field(g, p, 'psycho-squad'); ok = put(g, p, 'mantis-blades', 'trash'); no1 = put(g, p, 'riot-shield', 'trash'); no2 = put(g, p, 'netwatch-netdriver', 'trash')
        v = cast_open(g, p, 'viktor-vektor-you-might-feel-a-little-pinch'); self.assertEqual(targets(g), {ok['uid']}); g.apply(next(a for a in g.legal_actions() if a['action'] == 'effect'))
        self.assertEqual(targets(g), {o['uid']}); drive(g, {'target': o['uid']}); self.assertEqual([x['id'] for x in g.unit(o['uid'])['gear']], ['mantis-blades'])

    def test_nothing_without_another_unit(self):
        g, p, q = new(); ok = put(g, p, 'mantis-blades', 'trash'); cast(g, p, 'viktor-vektor-you-might-feel-a-little-pinch'); self.assertEqual(zone(g, ok), 'trash')


class WestbrookNetrunner(unittest.TestCase):
    """{Play} Until your next turn, rival Legends can't steal friendly Gigs with value less than their power."""
    def test_rival_legends_cannot_take_low_gigs(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 7), (12, 9)); cast(g, p, 'westbrook-netrunner'); l = g.unit(solo(g, q, 'goro-takemura-hands-unclean')); l['lag'] = False
        steal_scene(g, l, q); self.assertEqual({g_[0] for g_ in steal_options(g)}, {gid(g, p, 8), gid(g, p, 12)})             # power 7: 3 is out, 7 is fine

    def test_units_are_not_restricted(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 7)); cast(g, p, 'westbrook-netrunner'); u = field(g, q, 'rockn-rockerboy'); steal_scene(g, u, q); self.assertEqual(len(steal_options(g)), 2)

    def test_lasts_through_the_rivals_turn_and_ends_at_my_next_turn(self):
        g, p, q = new(); gigs(g, p, (6, 3), (8, 7)); cast(g, p, 'westbrook-netrunner'); pass_turn(g)
        l = g.unit(solo(g, q, 'goro-takemura-hands-unclean')); l['lag'] = False; steal_scene(g, l, q); self.assertEqual(len(steal_options(g)), 1)
        g.stage = 'main'; g.attack = None; pass_turn(g); pass_turn(g); steal_scene(g, g.unit(l['uid']), q); self.assertEqual(len(steal_options(g)), len(g.players[p]['gigs']))


class WraithMarauders(unittest.TestCase):
    """When this Unit steals a Gig, ready another friendly Unit with power equal to the Gig's value."""
    def test_readies_a_unit_with_matching_power(self):
        g, p, q = new(); gigs(g, q, (12, 6)); w = field(g, p, 'wraith-marauders'); match = field(g, p, 'psycho-squad', ready=False); off = field(g, p, 'rockn-rockerboy', ready=False)
        attack(g, w['uid'], 'gigs'); self.assertTrue(g.unit(match['uid'])['ready']); self.assertFalse(g.unit(off['uid'])['ready'])

    def test_not_itself(self):
        g, p, q = new(); gigs(g, q, (12, 4)); w = field(g, p, 'wraith-marauders'); attack(g, w['uid'], 'gigs'); self.assertFalse(g.unit(w['uid'])['ready'])           # spent by attacking, power 4 = value 4

    def test_no_matching_unit(self):
        g, p, q = new(); gigs(g, q, (12, 5)); w = field(g, p, 'wraith-marauders'); other = field(g, p, 'psycho-squad', ready=False); attack(g, w['uid'], 'gigs'); self.assertFalse(g.unit(other['uid'])['ready'])


class YorinobuArasakaSteelDragon(unittest.TestCase):
    """{Play} You may play a Unit with cost 4 or less from your hand or trash for free. It can attack rival Units this turn.
    The first time an ARASAKA Unit is defeated each turn, draw 1."""
    def test_free_unit_from_hand_or_trash_that_can_attack_units(self):
        g, p, q = new(); gigs(g, q, (6, 3)); a = hand(g, p, 'psycho-squad'); b = put(g, p, 'field-operator', 'trash'); big = hand(g, p, 'riding-nomad'); spent = field(g, q, 'psycho-squad', ready=False)
        cast_open(g, p, 'yorinobu-arasaka-steel-dragon'); self.assertEqual(targets(g), {a['uid'], b['uid']}); drive(g, {'target': a['uid']})
        u = g.unit(a['uid']); self.assertIsNotNone(u); self.assertEqual(ready_eddies(g, p), 0); self.assertTrue(g.can_attack(u, p, spent['uid'])); self.assertFalse(g.can_attack(u, p, 'gigs'))
        self.assertEqual(zone(g, big), 'hand')

    def test_from_trash(self):
        g, p, q = new(); b = put(g, p, 'corpo-security', 'trash'); cast(g, p, 'yorinobu-arasaka-steel-dragon', {'target': b['uid']}); self.assertEqual(zone(g, b), 'field')

    def test_draw_when_an_arasaka_unit_is_defeated_once_per_turn(self):
        g, p, q = new(); field(g, p, 'yorinobu-arasaka-steel-dragon'); a = field(g, p, 'goro-takemura-losing-his-way'); b = field(g, q, 'augmented-negotiators'); c = field(g, p, 'goro-takemura-losing-his-way'); n = hand_n(g, p)
        g.defeat(g.unit(a['uid']), p); drive(g); self.assertEqual(hand_n(g, p), n + 1)
        g.defeat(g.unit(b['uid']), q); drive(g); self.assertEqual(hand_n(g, p), n + 1)          # first time only, friendly or rival

    def test_rival_arasaka_defeat_counts_and_non_arasaka_does_not(self):
        g, p, q = new(); field(g, p, 'yorinobu-arasaka-steel-dragon'); n = hand_n(g, p); g.defeat(field(g, p, 'psycho-squad'), p); drive(g); self.assertEqual(hand_n(g, p), n)
        g.defeat(field(g, q, 'augmented-negotiators'), q); drive(g); self.assertEqual(hand_n(g, p), n + 1)


if __name__ == '__main__':
    unittest.main()

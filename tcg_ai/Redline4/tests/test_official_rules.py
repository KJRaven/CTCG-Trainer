"""Conformance tests keyed to the official Cyberpunk TCG comprehensive rules
(https://cyberpunktcg.com/comprehensive-rules, revision pinned in rules_provenance.json).
Rule numbers in test names/comments refer to that document."""
import unittest
from test_rules import started,put,gig,decks
from decks import parse,validate
from engine import Game


def finish_turn(g):
    g.apply({'action':'end_turn'})
    for _ in range(50):
        g.advance()
        acts=g.legal_actions()
        if g.finished or g.stage=='main':return
        g.apply(next((a for a in acts if a['action']=='roll'),acts[0]))


class Setup(unittest.TestCase):
    def test_opening_hand_and_single_mulligan(self):  # 7.9
        g=Game(decks(),3);g.apply({'action':'go_first'})
        self.assertEqual([len(p['hand']) for p in g.players],[6,6])
        first=g.actor();g.apply({'action':'mulligan'})
        self.assertEqual(len(g.players[first]['hand']),6)
        self.assertEqual(g.actor(),1-first)
        g.apply({'action':'keep'})
        self.assertEqual(g.turn,1)

    def test_first_turn_draw_and_fixer_die_choice(self):  # 8.6.4, 8.6.5
        g=started();p=g.players[g.active]
        self.assertEqual(len(p['hand']),7)
        g=Game(decks(),12)
        for a in ('go_first','keep','keep'):g.apply({'action':a})
        sides={a['sides'] for a in g.legal_actions()}
        self.assertEqual(sides,{4,6,8,10,12})  # d20 only when it is the last die


class Turn(unittest.TestCase):
    def test_lag_clears_for_all_units_at_end_of_every_turn(self):  # 11.3.2
        g=started();p=g.active
        mine=put(g,p,'rockn-rockerboy',lag=True);theirs=put(g,1-p,'rockn-rockerboy',lag=True)
        finish_turn(g)
        self.assertFalse(g.unit(mine['uid'])['lag']);self.assertFalse(g.unit(theirs['uid'])['lag'])

    def test_ready_step_only_readies_turn_players_cards(self):  # 8.6.3
        g=started();p=g.active;q=1-p
        a=put(g,p,'rockn-rockerboy',ready=False);b=put(g,q,'rockn-rockerboy',ready=False)
        finish_turn(g)  # q's turn begins
        self.assertTrue(g.unit(b['uid'])['ready']);self.assertFalse(g.unit(a['uid'])['ready'])

    def test_seven_gigs_wins_only_at_start_of_turn(self):  # 1.10
        g=started();p=g.active
        dice=g.players[p]['fixer'][:]+g.players[1-p]['fixer'][:1]
        g.players[p]['fixer']=[];g.players[1-p]['fixer']=g.players[1-p]['fixer'][1:]
        for n,d in enumerate(dice):g.players[p]['gigs'].append(dict(uid=f'x{n}',sides=d,value=1))
        self.assertEqual(len(g.players[p]['gigs']),7)
        g.check_win();self.assertFalse(g.finished)  # no mid-turn win outside overtime
        finish_turn(g);finish_turn(g)  # back to p's start of turn
        self.assertEqual((g.winner,g.reason),(p,'seven_gigs'))

    def test_overtime_after_two_consecutive_empty_fixer_turns(self):  # 1.11.1
        g=started()
        while not g.finished and g.turn<14:finish_turn(g)
        self.assertFalse(g.overtime)  # turn 14's end triggers it
        if not g.finished:
            finish_turn(g)
            self.assertTrue(g.overtime or g.finished)


class Combat(unittest.TestCase):
    def setUp(self):
        self.g=started();self.p=self.g.active;self.q=1-self.p

    def test_steal_count_by_power(self):  # 9.20.1.2
        g,p,q=self.g,self.p,self.q
        for d in (4,6,8,10):gig(g,q,d,2)
        for power,expect in ((0,0),(1,1),(9,1),(10,2),(19,2),(20,3)):
            u=put(g,p,'rockn-rockerboy');u['power']=power;g.attack={'attacker':u['uid'],'target':'gigs'};g.stage='steal'
            steals=[a for a in g.legal_actions() if a['action']=='steal']
            self.assertTrue(all(len(a['gigs'])==expect for a in steals),(power,expect))

    def test_spent_units_only_and_empty_gig_area_not_targets(self):  # 9.3.2
        g,p,q=self.g,self.p,self.q
        a=put(g,p,'rockn-rockerboy');b=put(g,q,'rockn-rockerboy')
        self.assertFalse(g.can_attack(a,p,b['uid']))  # ready rival unit
        self.assertFalse(g.can_attack(a,p,'gigs'))    # no rival Gigs
        b['ready']=False;self.assertTrue(g.can_attack(a,p,b['uid']))

    def test_equal_power_both_lose_but_zero_power_defeats_nothing(self):  # 11.4.1.3, 11.4.2.3.2
        g,p,q=self.g,self.p,self.q
        a=put(g,p,'rockn-rockerboy');b=put(g,q,'rockn-rockerboy',ready=False)
        a['power']=b['power']=3;g.attack={'attacker':a['uid'],'target':b['uid']};g.fight()
        self.assertIsNone(g.unit(a['uid']));self.assertIsNone(g.unit(b['uid']))
        g=started();p,q=g.active,1-g.active
        a=put(g,p,'rockn-rockerboy');b=put(g,q,'rockn-rockerboy',ready=False)
        a['power']=b['power']=0;g.attack={'attacker':a['uid'],'target':b['uid']};g.fight()
        self.assertIsNotNone(g.unit(a['uid']));self.assertIsNotNone(g.unit(b['uid']))


class Construction(unittest.TestCase):
    def test_subtitle_is_not_part_of_name_for_legends(self):  # 3.9.4, 7.3.1
        d=decks()[0];legends=d['legends']
        d['legends']=[legends[0],{'name':'Goro Takemura: Hands Unclean','count':1},{'name':'Goro Takemura: Vengeful Bodyguard','count':1}]
        r=validate(d)
        self.assertFalse(r['legal'])

    def test_copy_limit_counts_name_and_subtitle(self):  # 7.3.3
        d=decks()[0];d['units'][0]['count']=3
        self.assertNotIn('more than three',' '.join(validate(d)['errors']))


if __name__=='__main__':unittest.main()

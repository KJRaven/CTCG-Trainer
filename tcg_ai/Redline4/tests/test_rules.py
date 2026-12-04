import json,os,random,tempfile,unittest
from copy import deepcopy
from pathlib import Path
from unittest import mock
from unittest.mock import patch
from agents import HeuristicAgent,OllamaAgent,AgentError
from card_catalog import CardCatalog
from coverage import SUPPORTED,PROGRAMS
from decks import parse,validate,require,DeckError,canonical
from engine import Game,RuleError
from match import run_match,replay
from optimizer import Search,mutations
ROOT=Path(__file__).resolve().parents[1]
def decks():return [parse((ROOT/'decks'/f'starter_{i}.txt').read_text()) for i in (1,2)]
def started():
    g=Game(decks(),12)
    for a in ('go_first','keep','keep'):g.apply({'action':a})
    g.apply(g.legal_actions()[0]);return g

def put(g,p,slug,zone='field',**kw):
    c=g.players[p]['deck'].pop();uid=c['uid'];c.clear();d=CardCatalog().by_id[slug]
    c.update({k:deepcopy(d[k]) for k in ('id','name','type','color','cost','power','ram','sellable','rules_text','classifications','ability_markers','go_solo')})
    c.update(uid=uid,owner=p,ready=True,face_up=True,lag=False,gear=[]);c.update(kw);g.players[p][zone].append(c);return c

def gig(g,p,sides,value):
    g.players[p]['fixer'].remove(sides);g.players[p]['gigs'].append(dict(uid=f'g{p}:{sides}',sides=sides,value=value))

class Construction(unittest.TestCase):
    def test_starters(self):
        for d in decks():self.assertTrue(validate(d)['ready']);self.assertEqual(validate(d)['main_count'],40)
    def test_four_copies(self):
        d=decks()[0];d['units'][0]['count']=4;self.assertFalse(validate(d)['legal'])
    def test_missing_legend_and_small_deck(self):
        d=decks()[0];d['legends'].pop();d['units'].pop();self.assertFalse(validate(d)['legal'])
    def test_unknown_and_bad_parse(self):
        with self.assertRaises(DeckError):parse('3 Rockn Rockerboy')
        d=decks()[0];d['units'][0]['name']='Not a card';self.assertFalse(validate(d)['ready'])
    def test_ram_limit(self):
        cat=CardCatalog();d=decks()[0];high=next(c for c in cat.by_id.values() if c['type']=='Unit' and c['ram']>2)
        d['units'][0]['name']=high['name'];self.assertFalse(validate(d)['legal'])
    def test_unsupported_blocks_engine(self):
        d=decks()[0];c=CardCatalog().by_id['rebecca-having-a-moment'];self.assertNotIn(c['id'],SUPPORTED)
        d['legends'][0]['name']=c['name'];self.assertFalse(validate(d)['ready'])
        with self.assertRaises(DeckError):Game([d,decks()[1]])
    def test_mutations_are_legal(self):
        ms=mutations(decks()[0]);self.assertGreater(len(ms),20)
        for m in ms:self.assertTrue(validate(m['deck'])['ready']);self.assertEqual(canonical(m['deck'])['legends'],canonical(decks()[0])['legends'])

class Rules(unittest.TestCase):
    def test_setup(self):
        g=started();p=g.players[g.active];self.assertEqual(len(p['hand']),7);self.assertEqual(sum(c['ready'] for c in p['legends']),1)
        self.assertNotIn(20,[a['sides'] for a in Game(decks()).legal_actions() if a['action']=='roll'])
    def test_hidden_information(self):
        g=started();o=g.observe(g.active);r=o['players'][1-g.active]
        self.assertEqual(set(r['hand']),{'count'});self.assertNotIn('deck',r)
        for c in r['legends']:self.assertEqual(set(c),{'uid','ready','face_up'});self.assertGreater(len(c['uid']),20)
    def test_illegal_action_atomic(self):
        g=started();before=g.digest()
        with self.assertRaises(RuleError):g.apply({'action':'play','card':'invented','cost':0})
        self.assertEqual(before,g.digest())
    def test_one_sell_only(self):
        g=started();a=next(a for a in g.legal_actions() if a['action']=='sell');g.apply(a)
        self.assertFalse(any(a['action']=='sell' for a in g.legal_actions()))
    def test_effect_sell_does_not_use_sell_for_turn(self):
        # Rule 11.12.2.2: an effect that says "Sell" is not the Sell for Turn action.
        g=started();p=g.active;g.auto_task(g.task(p,'bootleg'));self.assertFalse(g.sold)
        self.assertTrue(any(a['action']=='sell' for a in g.legal_actions()))
    def test_multiple_cards_same_turn(self):
        g=started();p=g.active
        for _ in range(12):put(g,p,'rockn-rockerboy','eddies',face_up=False)
        for _ in range(2):put(g,p,'rockn-rockerboy','hand')
        turn=g.turn
        for _ in range(2):
            a=next(a for a in g.legal_actions() if a['action']=='play' and g.card(a['card'])[0]['id']=='rockn-rockerboy');g.apply(a)
            while g.payment:g.apply(g.legal_actions()[0])
        self.assertEqual(g.turn,turn);self.assertGreaterEqual(len(g.players[p]['field']),2)
    def test_lag_and_restrictions(self):
        g=started();p=g.active;q=1-p;gig(g,q,4,4)
        c=put(g,p,'rockn-rockerboy',lag=True);self.assertFalse(g.can_attack(c,p,'gigs'))
        c['lag']=False;self.assertTrue(g.can_attack(c,p,'gigs'))
        c=put(g,p,'corpo-security');self.assertFalse(g.can_attack(c,p,'gigs'))
        c=put(g,p,'ruthless-lowlife');self.assertFalse(g.can_attack(c,p,'gigs'))
    def test_suppression_overrides_adrenaline(self):
        g=started();p=g.active;gig(g,1-p,4,1);c=put(g,p,'riding-nomad',lag=True)
        self.assertTrue(g.can_attack(c,p,'gigs'));put(g,1-p,'maxtac-suppression-team');self.assertFalse(g.can_attack(c,p,'gigs'))
    def test_blocker_cannot_reblock_self(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy');b=put(g,1-p,'secondhand-bombus',ready=False)
        g.apply({'action':'attack','card':a['uid'],'target':b['uid']});g.unit(b['uid'])['ready']=True
        self.assertFalse(any(x['action']=='block' and x['card']==b['uid'] for x in g.legal_actions()))
    def test_nonquick_unavailable_in_reactions(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy');b=put(g,1-p,'rockn-rockerboy',ready=False);put(g,1-p,'industrial-assembly','hand')
        g.apply({'action':'attack','card':a['uid'],'target':b['uid']})
        for a in g.legal_actions():
            if a['action']=='play':self.assertIn('Quick',g.card(a['card'])[0]['ability_markers'])
    def test_steals_by_count_not_values(self):
        g=started();p=g.active;gig(g,1-p,20,20);gig(g,1-p,4,4);c=put(g,p,'rockn-rockerboy',power=10)
        g.attack={'attacker':c['uid'],'target':'gigs'};g.stage='steal';choices=g.legal_actions();self.assertEqual(len(choices[0]['gigs']),2)
        g.apply(choices[0]);self.assertEqual(len(g.players[1-p]['gigs']),0)
    def test_zero_power_steals_none(self):
        g=started();p=g.active;gig(g,1-p,20,20);c=put(g,p,'secondhand-bombus',power=0);g.attack={'attacker':c['uid'],'target':'gigs'};g.stage='steal'
        self.assertEqual(g.legal_actions(),[{'action':'steal','gigs':[]}])
    def test_zero_power_tie_defeats_neither(self):
        g=started();p=g.active;a=put(g,p,'secondhand-bombus',power=0);b=put(g,1-p,'secondhand-bombus',power=0,ready=False)
        g.attack={'attacker':a['uid'],'target':b['uid']};g.fight();self.assertIsNotNone(g.unit(a['uid']));self.assertIsNotNone(g.unit(b['uid']))
    def test_tie_defeats_both(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy');b=put(g,1-p,'rockn-rockerboy',ready=False)
        g.attack={'attacker':a['uid'],'target':b['uid']};g.fight();self.assertIsNone(g.unit(a['uid']));self.assertIsNone(g.unit(b['uid']));g.check()
    def test_fight_defeats_before_win_triggers(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy',power=10);b=put(g,1-p,'rockn-rockerboy',power=1)
        gear=put(g,p,'satori-sword-of-saburo','hand');g.players[p]['hand'].remove(gear);a['gear'].append(gear)
        g.attack={'attacker':a['uid'],'target':b['uid']};n=len(g.players[p]['hand']);g.fight()
        self.assertIsNone(g.unit(b['uid']));self.assertEqual(len(g.players[p]['hand']),n);self.assertTrue(g.pending.pending)
        g.apply(g.legal_actions()[0]);self.assertEqual(len(g.players[p]['hand']),n+1)
    def test_reboot_prevents_defeat(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy',power=10);b=put(g,1-p,'rockn-rockerboy',power=1)
        g.add_mod('reboot',str(p));g.attack={'attacker':a['uid'],'target':b['uid']};g.fight();self.assertIsNotNone(g.unit(b['uid']))
    def test_safety_defeats_after_fight(self):
        g=started();p=g.active;a=put(g,p,'rockn-rockerboy',power=10);b=put(g,1-p,'rockn-rockerboy',power=1)
        g.add_mod('safety',b['uid']);g.attack={'attacker':a['uid'],'target':b['uid']};g.fight();self.assertIsNotNone(g.unit(a['uid']))
        g.apply(g.legal_actions()[0]);self.assertIsNone(g.unit(a['uid']))
    def test_bottom_moves_gear_and_removes_legend(self):
        g=started();p=g.active;c=put(g,p,'adam-smasher-ender-of-legends');gear=put(g,p,'mantis-blades','hand');g.players[p]['hand'].remove(gear);c['gear'].append(gear)
        g.bottom(c);self.assertEqual(g.card(c['uid'])[2],'removed');self.assertEqual(g.card(gear['uid'])[2],'deck');g.check()
    def test_riot_solo_cost(self):
        g=started();p=g.active;c=put(g,p,'adam-smasher-ender-of-legends','legends');b=put(g,1-p,'rockn-rockerboy');gear=put(g,1-p,'riot-shield','hand');g.players[1-p]['hand'].remove(gear);b['gear'].append(gear)
        self.assertEqual(g.cost(c,p,True),c['cost']+2)
    def test_pairs_disjoint(self):
        g=started();p=1-g.active
        for d in (4,6,8):gig(g,p,d,1)
        self.assertEqual(g.pairs(p),1)
    def test_unknown_effect_rejected(self):
        g=started();g.flow=[g.task(g.active,'invented')]
        with self.assertRaises(RuleError):g.advance()
    def test_conditional_squadron_checks_resolution(self):
        g=started();p=g.active;c=put(g,p,'maxtac-squadron',ready=False);snap=deepcopy(c);c['ready']=True
        g.auto_task(g.task(p,'squadron_end',source=snap));self.assertFalse(g.flow)
    def test_dexter_condition_checks_resolution(self):
        g=started();p=g.active;c=put(g,p,'dexter-deshawn-one-last-chance');g.defeat(c,p)
        self.assertEqual(g.pending.pending[0]['kind'],'dexter_defeated')
    def test_all_program_handlers(self):
        for slug in PROGRAMS:
            with self.subTest(slug=slug):
                g=started();p=g.active
                for side in (0,1):
                    for d in list(g.players[side]['fixer'])[:3]:gig(g,side,d,1)
                    put(g,side,'rockn-rockerboy');put(g,side,'secondhand-bombus',ready=False)
                c=put(g,p,slug,'hand');g.execute_paid(p,{'action':'play','card':c['uid']})
                for _ in range(30):
                    g.advance()
                    if not g.flow and not g.pending.pending:break
                    actions=g.legal_actions();self.assertTrue(actions);g.apply(actions[-1])
                self.assertEqual(g.card(c['uid'])[2],'trash');g.check()
    def test_empty_draw_loses(self):
        g=started();p=g.active;g.players[p]['trash']+=g.players[p]['deck'];g.players[p]['deck']=[];g.draw(p)
        self.assertEqual(g.result()['winner'],1-p);self.assertEqual(g.reason,'deck_out');g.check()

class Integration(unittest.TestCase):
    def test_complete_games_and_replay(self):
        for seed in range(4):
            r=run_match(decks(),[HeuristicAgent(seed),HeuristicAgent(seed+1)],seed)
            self.assertEqual(r['status'],'completed',r.get('reason'));self.assertEqual(replay(r)['winner'],r['winner'])
    def test_limits_not_wins(self):
        r=run_match(decks(),[HeuristicAgent(),HeuristicAgent()],max_actions=1)
        self.assertEqual(r['status'],'incomplete');self.assertIsNone(r['winner'])
    def test_bad_model_not_pass(self):
        a=OllamaAgent('test',retries=2)
        with patch.object(a,'request',return_value={'response':'{"action_id":"999"}'}):
            r=run_match(decks(),[a,a]);self.assertEqual(r['status'],'error');self.assertIsNone(r['winner']);self.assertEqual(r['events'],[])
    def test_model_retry(self):
        a=OllamaAgent('test');a.request=lambda p:{'response':'{"action_id":"0"}'}
        self.assertEqual(a.choose({},[{'action':'keep'}]),0)
    def test_stopped_search(self):
        with tempfile.TemporaryDirectory() as path:
            s=Search(decks(),[HeuristicAgent(),HeuristicAgent()],path,stop=lambda:True).run();self.assertEqual(s['status'],'stopped')
    def test_complete_search(self):
        with tempfile.TemporaryDirectory() as path:
            s=Search(decks(),[HeuristicAgent(3),HeuristicAgent(4)],path,{'rounds':1,'games_per_evaluation':2,'final_games':2}).run()
            self.assertEqual(s['status'],'completed',s['phase']);self.assertEqual(len(s['changes']),1);self.assertTrue(validate(s['best']['deck'])['ready']);self.assertTrue((Path(path)/'best_deck.txt').exists())
    def test_web_validation(self):
        from app import app
        with app.test_client() as c:
            self.assertEqual(c.get('/').status_code,200)
            self.assertTrue(c.post('/api/validate',json={'text':(ROOT/'decks/starter_1.txt').read_text()}).json['ready'])
            self.assertEqual(c.post('/api/start',json={}).status_code,400)
            self.assertEqual(c.post('/api/stop',json={},headers={'Origin':'https://untrusted.example'}).status_code,403)
            self.assertEqual(c.get('/api/catalog').status_code,200)
class DashboardSecurity(unittest.TestCase):
    def setUp(self):
        import app as m;self.m=m;m.app.config.update(AUTH_TOKEN=None,LOCAL_ONLY=True)
    def tearDown(self):self.m.app.config.update(AUTH_TOKEN=None,LOCAL_ONLY=True)
    def test_localhost_only_mode_rejects_foreign_host(self):
        with self.m.app.test_client() as c:
            self.assertEqual(c.get('/api/catalog',base_url='http://127.0.0.1:5000').status_code,200)
            self.assertEqual(c.get('/api/catalog',base_url='http://localhost:5000').status_code,200)
            self.assertEqual(c.get('/api/catalog',base_url='http://192.168.1.50:5000').status_code,403)
            self.assertEqual(c.get('/api/catalog',base_url='http://evil.example').status_code,403)
    def test_token_required_when_exposed(self):
        import base64
        self.m.app.config.update(AUTH_TOKEN='s3cret-token-123',LOCAL_ONLY=False)
        with self.m.app.test_client() as c:
            r=c.get('/api/catalog',base_url='http://192.168.1.50:5000');self.assertEqual(r.status_code,401);self.assertIn('Basic',r.headers['WWW-Authenticate'])
            self.assertEqual(c.get('/').status_code,401)
            self.assertEqual(c.post('/api/start',json={}).status_code,401)
            self.assertEqual(c.get('/api/catalog',headers={'Authorization':'Bearer wrong'}).status_code,401)
            self.assertEqual(c.get('/api/catalog',headers={'Authorization':'Bearer s3cret-token-123'}).status_code,200)
            basic='Basic '+base64.b64encode(b'user:s3cret-token-123').decode()
            self.assertEqual(c.get('/',headers={'Authorization':basic}).status_code,200)
    def test_default_binds_all_interfaces_open_with_warning(self):
        with mock.patch.dict(os.environ,{'REDLINE_TOKEN':''}),mock.patch.object(self.m.app,'run') as run,mock.patch('builtins.print') as pr:
            self.m.main([]);self.assertEqual(run.call_args.kwargs['host'],'0.0.0.0');self.assertIsNone(self.m.app.config['AUTH_TOKEN']);self.assertFalse(self.m.app.config['LOCAL_ONLY'])
            self.assertIn('NO login',' '.join(str(c.args[0]) for c in pr.call_args_list))
        with self.m.app.test_client() as c:self.assertEqual(c.get('/api/catalog',base_url='http://192.168.1.50:5000').status_code,200)
    def test_token_enables_login_and_short_token_rejected(self):
        with mock.patch.dict(os.environ,{'REDLINE_TOKEN':'abcdefghijkl'}),mock.patch.object(self.m.app,'run'):
            self.m.main([]);self.assertEqual(self.m.app.config['AUTH_TOKEN'],'abcdefghijkl')
        with mock.patch.dict(os.environ,{'REDLINE_TOKEN':'short'}):
            with self.assertRaises(SystemExit):self.m.main([])
    def test_localhost_flag(self):
        with mock.patch.dict(os.environ,{'REDLINE_TOKEN':''}),mock.patch.object(self.m.app,'run') as run:
            self.m.main(['--host','127.0.0.1']);self.assertEqual(run.call_args.kwargs['host'],'127.0.0.1');self.assertTrue(self.m.app.config['LOCAL_ONLY'])
    def test_api_keys_not_exposed(self):
        with mock.patch.dict(os.environ,{'ANTHROPIC_API_KEY':'sk-secret-xyz','OPENAI_API_KEY':'sk-secret-abc'}):
            with self.m.app.test_client() as c:
                for path in ('/','/api/catalog','/api/starters','/api/runs','/api/status'):
                    self.assertNotIn(b'sk-secret',c.get(path).data)
if __name__=='__main__':unittest.main()

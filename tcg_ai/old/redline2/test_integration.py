import ast
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import httpx
import app
from deck_validator import DeckValidator
from game_engine import GameEngine
from web_dashboard import Dashboard
import run_tournament


def sample_decks():
    tree = ast.parse(Path(__file__).with_name('run_tournament.py').read_text())
    return [n.value.value for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('deck_a_text','deck_b_text') for t in n.targets)]


class Integration(unittest.TestCase):
    def test_parser(self):
        for text in sample_decks():
            deck=DeckValidator().load_deck_text(text)
            self.assertEqual(len(deck['legends']),3)
            self.assertTrue(DeckValidator().validate(deck)[0])
            self.assertIn('RAM', DeckValidator().validate(deck)[2][0])
        self.assertEqual(DeckValidator().load_deck_text(sample_decks()[0])['legends'][0]['name'],'Muamar Reyes: El Capitán')

    def test_full_pipeline(self):
        with tempfile.TemporaryDirectory() as temp:
            path=temp+'/stats.json'; dashboard=Dashboard(path); client=app.app.test_client()
            engine=GameEngine(); replies=iter([{'action':'play_card','card_name':'<unsafe>'},{'action':'attack','unit_name':'U','target_unit':'V'},{'action':'fight','attacker':'A','defender':'B'},{'action':'steal','gig_value':3},{'action':'pass'},{'action':'pass','error':'timeout'}]); engine.get_ollama_response=lambda *a:next(replies)
            seen=[]
            def event(e):
                dashboard.handle_event(e)
                with patch.object(app,'STATS_PATH',path):
                    snapshot=client.get('/api/stats').json
                    if e['type']=='action':seen.append(len(snapshot['active_match']['turns']))
            result=engine.run_match(*sample_decks(),on_event=event,max_turns=3)
            self.assertEqual(seen,[1,2,3,4,5,6]);self.assertEqual(result['turns'][0]['response']['card_name'],'<unsafe>')
            self.assertEqual(result['turns'][2]['turn'],2)
            self.assertEqual(result['turns'][-1]['resolution'],'error')
            self.assertEqual(result['status'],'completed')
            dashboard.record_match(result['deck_a'],result['duration'],result['deck_b'],result)
            dashboard.record_match(result['deck_a'],result['duration'],result['deck_b'],result)
            self.assertEqual(dashboard.data['total_games'],1)
            dashboard.record_improvement({'reason':'Try a swap'})
            self.assertFalse(dashboard.data['improvements'][0]['applied'])
            self.assertEqual(len(Dashboard(path).data['matches'][0]['turns']),6)
            engine.close()

    def test_ollama_errors(self):
        engine=GameEngine();engine.client.close()
        for payload in ['[]','garbage','{"action":"invent"}']:
            engine.client=httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'response':payload})))
            self.assertIn('error',engine.get_ollama_response('model','prompt'));engine.close()

    def test_retention_migration_failure(self):
        with tempfile.TemporaryDirectory() as t:
            path=t+'/stats.json';Path(path).write_text(json.dumps({'decks':[],'matches':[],'total_games':0}))
            d=Dashboard(path)
            for i in range(55):d.record_match('A',1,'B')
            self.assertEqual(len(d.data['matches']),50);self.assertEqual(len({m['id'] for m in d.data['matches']}),50)
            e=GameEngine();e.get_ollama_response=lambda *a:(_ for _ in ()).throw(RuntimeError('stopped'))
            with self.assertRaises(RuntimeError):e.run_match(*sample_decks(),on_event=d.handle_event,max_turns=1)
            self.assertEqual(d.data['active_match']['status'],'failed');e.close()
            Path(path).write_text('{')
            with self.assertRaises(json.JSONDecodeError):Dashboard(path)
            with patch.object(app,'STATS_PATH',path):self.assertEqual(app.app.test_client().get('/api/stats').status_code,503)
            self.assertEqual(Path(path).read_text(),'{')

    def test_runner_watcher_failure(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'TCG_STATS_PATH':t+'/stats.json'}),patch('sys.argv',['run_tournament.py','--matches','2','--turns','1']),patch.object(GameEngine,'get_ollama_response',return_value={'action':'pass'}),patch.object(run_tournament,'check_deck_improvement',side_effect=RuntimeError('offline')):
            run_tournament.main()
            data=json.loads(Path(t+'/stats.json').read_text())
            self.assertEqual(data['total_games'],2);self.assertEqual(len(data['improvements']),2)
            self.assertEqual(len(data['matches'][0]['turns']),2)

if __name__=='__main__':unittest.main()

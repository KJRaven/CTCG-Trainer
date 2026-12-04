import ast,unittest
from pathlib import Path
from deck_validator import DeckValidator
from setup_state import SetupState
class SetupTests(unittest.TestCase):
 def decks(self):
  nodes=ast.walk(ast.parse(Path('run_tournament.py').read_text()))
  return [DeckValidator().load_deck_text(n.value.value) for n in nodes if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('deck_a_text','deck_b_text') for t in n.targets)]
 def test_setup_and_hidden_information(self):
  s=SetupState(self.decks(),42);s.apply(s.actor,{'action':'go_first'})
  self.assertEqual(sum(c['ready'] for c in s.players[s.first]['legends']),1)
  for p in s.players:self.assertEqual(len(p['hand']),6)
  view=s.observe(s.actor);self.assertEqual(view['players'][1-s.actor]['hand'],{'count':6})
  self.assertNotIn('name',view['players'][s.actor]['legends'][0])
  s.apply(s.actor,{'action':'mulligan'});s.apply(s.actor,{'action':'keep'})
  s.check_invariants();self.assertTrue(s.finished)
 def test_deterministic_shuffle(self):
  self.assertEqual(SetupState(self.decks(),17).players,SetupState(self.decks(),17).players)
if __name__=='__main__':unittest.main()

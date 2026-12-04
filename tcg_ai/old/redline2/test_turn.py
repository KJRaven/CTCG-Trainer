import unittest
from copy import deepcopy
from card_catalog import CardCatalog
from turn_state import MainPhase

def card(name,i):return dict(deepcopy(CardCatalog().lookup(name)),instance_id=str(i),ready=True,face_up=True)
def fixture():
 p={k:[] for k in ('deck','hand','field','legends','eddies','trash')}
 p['field']=[card("Rockn' Rockerboy",'unit')]
 p['hand']=[card('Mantis Blades',1),card('Mantis Blades',2)]
 p['eddies']=[dict(card('Mantis Blades','e1'),face_up=False),dict(card('Mantis Blades','e2'),face_up=False)]
 return MainPhase([p,deepcopy({k:[] for k in p})],0)
class TurnTests(unittest.TestCase):
 def test_two_cards_same_turn(self):
  s=fixture()
  for _ in range(2):s.apply(next(a for a in s.legal_actions() if a['action']=='play'))
  self.assertEqual(len(s.players[0]['field'][0]['attachments']),2)
  self.assertFalse(s.ended);self.assertEqual(len(s.resources()),0)
 def test_sell_once(self):
  s=fixture();s.apply(next(a for a in s.legal_actions() if a['action']=='sell'))
  self.assertFalse(any(a['action']=='sell' for a in s.legal_actions()))
 def test_invalid_payment_rollback(self):
  s=fixture();before=deepcopy(s.players)
  a=next(a for a in s.legal_actions() if a['action']=='play');a['payment']=[]
  with self.assertRaises(ValueError):s.apply(a)
  self.assertEqual(before,s.players)
 def test_unknown_effect_not_playable(self):
  s=fixture();s.players[0]['hand']=[card('Floor It',3)]
  self.assertFalse(any(a['action']=='play' for a in s.legal_actions()))
if __name__=='__main__':unittest.main()

import unittest
from card_catalog import CardCatalog
from deck_validator import DeckValidator
from rules_runtime import run_decisions, AgentDecisionError
class Backend:
    def __init__(self): self.n=0
    @property
    def finished(self): return self.n==3
    def result(self): return self.n
    def decision_player(self): return 'A'
    def legal_actions(self,p): return [{'play':self.n}]
    def observe(self,p): return {'played':self.n}
    def validate(self,p,a): assert a=={'play':self.n}
    def apply(self,p,a): self.n+=1
    def check_invariants(self): assert 0<=self.n<=3
class Tests(unittest.TestCase):
    def test_catalog(self):
        c=CardCatalog(); self.assertEqual(len(c.by_id),152)
        self.assertEqual(c.lookup('Mantis Blades')['cost'],1)
        with self.assertRaises(ValueError): c.lookup('imaginary card')
    def test_repeated_decisions(self):
        self.assertEqual(run_decisions(Backend(),lambda p,q:{'action_id':'0'}),3)
    def test_invalid_no_mutation(self):
        b=Backend()
        with self.assertRaises(AgentDecisionError): run_decisions(b,lambda p,q:{'action_id':'999'})
        self.assertEqual(b.n,0)
    def test_duplicate_legends(self):
        d={'legends':[{'name':'V: Streetkid'},{'name':'V: Corporate Exile'},{'name':'Hanako Arasaka: Daughter of the Emperor'}]}
        valid,errors,_=DeckValidator().validate(d)
        self.assertFalse(valid);self.assertTrue(any('base names' in e for e in errors))
if __name__=='__main__': unittest.main()

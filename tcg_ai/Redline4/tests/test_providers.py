import os,types,unittest
from unittest import mock
from agents import ClaudeAgent,OpenAIAgent,make_agent,AgentError,parse_json

class FakeAnthropic:
    def __init__(self,texts):
        self.texts=list(texts);self.calls=[]
        self.messages=types.SimpleNamespace(create=self.create)
    def create(self,**kw):
        self.calls.append(kw);return types.SimpleNamespace(content=[types.SimpleNamespace(type='text',text=self.texts.pop(0))])
class FakeOpenAI:
    def __init__(self,texts):
        self.texts=list(texts);self.calls=[]
        self.chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))
    def create(self,**kw):
        self.calls.append(kw);return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=self.texts.pop(0)))])

ACTIONS=[{'action':'keep'},{'action':'mulligan'}]
class Providers(unittest.TestCase):
    def test_claude_retries_then_chooses(self):
        c=FakeAnthropic(['nonsense','```json\n{"action_id":"1"}\n```'])
        a=ClaudeAgent(client=c);self.assertEqual(a.choose({'you':0},ACTIONS),1)
        self.assertEqual(c.calls[0]['model'],'claude-sonnet-5-5');self.assertEqual(len(c.calls),2)
    def test_openai_chooses(self):
        c=FakeOpenAI(['{"action_id":"0"}']);a=OpenAIAgent('m',client=c)
        self.assertEqual(a.choose({'you':0},ACTIONS),0);self.assertEqual(c.calls[0]['model'],'m')
    def test_invalid_always_raises(self):
        with self.assertRaises(AgentError):ClaudeAgent(client=FakeAnthropic(['{"action_id":"9"}']*3)).choose({'you':0},ACTIONS)
    def test_missing_key_is_clear_error(self):
        with mock.patch.dict(os.environ,{},clear=True):
            for p in ('claude','openai'):
                try:make_agent(p)
                except AgentError as e:self.assertTrue('API_KEY' in str(e) or 'SDK' in str(e))
                else:self.fail('expected AgentError')
    def test_parse_json_fence(self):self.assertEqual(parse_json('```\n{"a":1}\n```'),{'a':1})
    def test_unknown_provider(self):
        with self.assertRaises(ValueError):make_agent('x')
if __name__=='__main__':unittest.main()

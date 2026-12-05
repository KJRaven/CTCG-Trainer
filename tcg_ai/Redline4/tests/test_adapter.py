import io,json,threading,unittest
from unittest import mock
from urllib.error import URLError
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from agents import OllamaAgent
class Adapter(unittest.TestCase):
    def test_retries_a_dropped_connection_only_after_a_first_answer(self):
        down=URLError('refused');ok=lambda:io.BytesIO(b'{"response":"x"}')
        agent=OllamaAgent('m');prompt='{"legal_actions":{"0":{}}}'
        with mock.patch('time.sleep') as sleep:
            with mock.patch.object(agent.opener,'open',side_effect=[down]),self.assertRaises(URLError):agent.request(prompt)
            with mock.patch.object(agent.opener,'open',side_effect=[ok(),down,down,ok()]):
                agent.request(prompt);self.assertEqual(agent.request(prompt)['response'],'x')
            self.assertEqual(sleep.call_count,2)
    def test_real_http_transport(self):
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                body=json.dumps({'response':'{"action_id":"1"}'}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            agent=OllamaAgent('mock-local-model','http://127.0.0.1:'+str(server.server_port),timeout=5)
            self.assertEqual(agent.choose({'you':0},[{'action':'keep'},{'action':'mulligan'}]),1)
            self.assertEqual(received[0]['model'],'mock-local-model');self.assertFalse(received[0]['stream']);self.assertEqual(received[0]['format']['properties']['action_id']['enum'],['0','1']);self.assertFalse(received[0]['think'])
        finally:server.shutdown();server.server_close();thread.join()

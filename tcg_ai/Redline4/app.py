"""Local Redline dashboard. Run: python app.py"""
import argparse,hmac,ipaddress,json,os,threading
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import build_opener,ProxyHandler
from urllib.parse import urlparse
from flask import Flask,jsonify,request,send_from_directory
from agents import make_agent,AgentError,PROVIDERS
from card_catalog import CardCatalog
from coverage import SUPPORTED,ENGINE_VERSION,RULES_VERSION
from decks import parse,validate
from optimizer import Search
ROOT=Path(__file__).resolve().parent
app=Flask(__name__);app.config['MAX_CONTENT_LENGTH']=300000;app.config['AUTH_TOKEN']=None;app.config['LOCAL_ONLY']=True
lock=threading.Lock();worker=None;cancel=threading.Event();current=None

def endpoint(value):
    if not isinstance(value,str):raise ValueError('Model URL must be text')
    u=urlparse(value)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password:raise ValueError('Use an HTTP(S) Ollama URL without credentials')
    return value.rstrip('/')

def is_loopback(host):
    if host=='localhost':return True
    try:return ipaddress.ip_address(host).is_loopback
    except ValueError:return False

def request_token():
    auth=request.authorization
    if auth and auth.type=='basic':return auth.password or ''
    header=request.headers.get('Authorization','')
    return header[7:].strip() if header[:7].lower()=='bearer ' else ''

@app.before_request
def guard():
    token=app.config['AUTH_TOKEN']
    if token:
        if not hmac.compare_digest(request_token().encode(),token.encode()):
            return jsonify(error='Authentication required'),401,{'WWW-Authenticate':'Basic realm="Redline4 dashboard"'}
    elif app.config['LOCAL_ONLY']:
        # Loopback-only mode: reject foreign Host headers (DNS-rebinding defence).
        host=(request.host or '').rsplit(':',1)[0].strip('[]')
        if not is_loopback(host):return jsonify(error='Host not allowed; dashboard is localhost-only'),403

@app.before_request
def local_origin():
    origin=request.headers.get('Origin')
    if origin and origin.rstrip('/')!=request.host_url.rstrip('/'):return jsonify(error='Cross-origin requests denied'),403

@app.errorhandler(ValueError)
def bad(e):return jsonify(error=str(e)),400

@app.get('/')
def index():return send_from_directory(ROOT/'static','index.html')

@app.get('/api/catalog')
def catalog():
    cat=CardCatalog()
    return jsonify(engine=ENGINE_VERSION,rules=RULES_VERSION,snapshot=cat.data['snapshot_date'],cards=[dict(c,implemented=c['id'] in SUPPORTED) for c in cat.by_id.values()])

@app.get('/api/starters')
def starters():return jsonify([(ROOT/'decks'/f'starter_{i}.txt').read_text(encoding='utf-8') for i in (1,2)])

@app.post('/api/validate')
def check_deck():
    d=parse((request.get_json() or {}).get('text'));return jsonify(deck=d,**validate(d))

@app.post('/api/start')
def start():
    global worker,current,cancel
    data=request.get_json() or {}
    decks=[parse(data.get('deck_a')),parse(data.get('deck_b'))]
    seed=data.get('seed',1)
    if type(seed) is not int:raise ValueError('Seed must be integer')
    timeout=data.get('timeout',120)
    if type(timeout) is not int or not 1<=timeout<=600:raise ValueError('Timeout must be 1–600 seconds')
    provider=data.get('provider','ollama')
    if provider not in PROVIDERS:raise ValueError('Provider must be one of: '+', '.join(PROVIDERS))
    model=(data.get('model') or '').strip() or None
    url=endpoint(data['url']) if data.get('url') else None
    if provider=='claude':url=None
    try:agents=[make_agent(provider,model,url,timeout) for _ in range(2)]
    except AgentError as e:raise ValueError(str(e))
    config={k:data[k] for k in ('rounds','games_per_evaluation','final_games','seed','lock_legends') if k in data}
    if 'lock_legends' in config and type(config['lock_legends']) is not bool:raise ValueError('lock_legends must be boolean')
    with lock:
        if worker and worker.is_alive():return jsonify(error='A run is already active'),409
        run_id=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f');event=threading.Event()
        search=Search(decks,agents,ROOT/'runs'/run_id,config,stop=event.is_set)
        current=run_id;cancel=event;worker=threading.Thread(target=search.run,daemon=True);worker.start()
    return jsonify(run_id=run_id)

@app.post('/api/stop')
def stop():
    cancel.set();return jsonify(message='Stopping after the current model decision completes (including retries); partial games will not be scored.')

@app.get('/api/runs')
def runs():return jsonify(sorted([p.name for p in (ROOT/'runs').glob('*') if p.is_dir()],reverse=True))

def run_path(run_id):
    if not run_id or any(c not in '0123456789_' for c in run_id):raise ValueError('Invalid run ID')
    return ROOT/'runs'/run_id

@app.get('/api/status')
def status():
    run_id=request.args.get('run') or current
    if not run_id:return jsonify(status='idle')
    path=run_path(run_id)/'status.json'
    if not path.exists():return jsonify(error='Run not found'),404
    state=json.loads(path.read_text(encoding='utf-8'))
    if state['status'] in ('running','starting') and (run_id!=current or not worker or not worker.is_alive()):state.update(status='interrupted',phase='Process stopped. Saved matches remain available; start a new run.')
    return jsonify(run_id=run_id,**state)

@app.get('/api/download/<run_id>/<name>')
def download(run_id,name):
    if name not in ('best_deck.txt','best_deck.json','status.json','run_config.json'):return jsonify(error='Unknown file'),404
    return send_from_directory(run_path(run_id),name,as_attachment=True)

@app.get('/api/match/<run_id>/<match_id>')
def transcript(run_id,match_id):
    if len(match_id)!=32 or any(c not in '0123456789abcdef' for c in match_id):raise ValueError('Invalid match ID')
    return send_from_directory(run_path(run_id)/'matches',match_id+'.json',as_attachment=True)

def main(argv=None):
    ap=argparse.ArgumentParser(description='Redline4 dashboard (listens on all interfaces by default)')
    ap.add_argument('--host',default=os.environ.get('REDLINE_HOST','0.0.0.0'),help='Interface to bind (default 0.0.0.0, reachable from your network). Use 127.0.0.1 for localhost-only.')
    ap.add_argument('--port',type=int,default=int(os.environ.get('REDLINE_PORT','5000')))
    a=ap.parse_args(argv)
    token=os.environ.get('REDLINE_TOKEN','').strip()
    if token and len(token)<12:raise SystemExit('REDLINE_TOKEN must be at least 12 characters (or unset it to disable login).')
    exposed=not is_loopback(a.host)
    app.config['LOCAL_ONLY']=not exposed
    app.config['AUTH_TOKEN']=token or None
    if token:print('Login required: use any username and the REDLINE_TOKEN value as the password. Traffic is plain HTTP.')
    elif exposed:print(f'WARNING: dashboard is open to the network on {a.host}:{a.port} with NO login. Anyone who can reach this port can start runs and download results. Set REDLINE_TOKEN to require a password, or use --host 127.0.0.1.')
    print(f'Open http://127.0.0.1:{a.port} — keep this terminal open')
    app.run(host=a.host,port=a.port,debug=False,threaded=True)

if __name__=='__main__':main()

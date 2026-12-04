"""Single-writer tournament telemetry. Flask only reads this file."""
import json
import os
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def stats_path():
    return os.environ.get('TCG_STATS_PATH', '/tmp/tcg_stats.json')


def now():
    return datetime.now(timezone.utc).isoformat()


class Dashboard:
    def __init__(self, path=None):
        self.path = path or stats_path()
        try:
            with open(self.path, encoding='utf-8') as f:
                self.data = json.load(f)
            if not isinstance(self.data, dict):
                raise ValueError('Stats must be an object; existing file left untouched')
        except FileNotFoundError:
            self.reset()
        for key, default in [('decks', []), ('matches', []), ('improvements', []), ('total_games', 0)]:
            self.data.setdefault(key, default)
        active = self.data.get('active_match')
        if active and active.get('status') == 'running':
            active.update(status='interrupted', error='Previous runner stopped before finishing.')
        self._save()

    def reset(self):
        self.data = dict(decks=[], matches=[], improvements=[], total_games=0)

    def add_decks(self, names):
        for name in names:
            if not any(d['name'] == name for d in self.data['decks']):
                self.data['decks'].append(dict(name=name, wins=0, losses=0))
        self._save()

    def handle_event(self, event):
        kind = event['type']
        if kind == 'match_started':
            self.data['active_match'] = deepcopy(event['match'])
            self.data['engine_mode'] = 'proposal_only'
        else:
            active = self.data.get('active_match')
            if not active or active['id'] != event['match_id']:
                raise ValueError('Event does not match active match')
            if kind == 'thinking':
                active['thinking'] = {k: event[k] for k in ('player', 'model', 'turn')}
            elif kind == 'action':
                active['turns'].append(deepcopy(event['event']))
                active.pop('thinking', None)
            elif kind == 'match_completed':
                self.data['active_match'] = deepcopy(event['match'])
            elif kind == 'match_failed':
                active.update(status='failed', error=event['error'])
                active.pop('thinking', None)
        self.data['heartbeat'] = now()
        self._save()

    def record_match(self, winner_name, duration, opponent_name=None, match_data=None):
        if opponent_name is None:
            opponent_name = next((d['name'] for d in self.data['decks'] if d['name'] != winner_name), 'Unknown')
        record = deepcopy(match_data or {})
        record.setdefault('id', uuid4().hex)
        if any(m.get('id') == record['id'] for m in self.data['matches']):
            return
        self.add_decks([winner_name, opponent_name])
        for deck in self.data['decks']:
            if deck['name'] == winner_name: deck['wins'] += 1
            elif deck['name'] == opponent_name: deck['losses'] += 1
        record.update(winner=winner_name, opponent=opponent_name, duration=round(duration, 3), timestamp=now())
        self.data['matches'].append(record)
        self.data['matches'] = self.data['matches'][-50:]
        self.data['total_games'] += 1
        self._save()

    def record_improvement(self, improvement):
        self.data['improvements'].append({**improvement, 'timestamp': now(), 'applied': False})
        self.data['improvements'] = self.data['improvements'][-20:]
        self._save()

    def _save(self):
        parent = Path(self.path).resolve().parent
        parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=parent, suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

    def get_stats(self):
        return self.data

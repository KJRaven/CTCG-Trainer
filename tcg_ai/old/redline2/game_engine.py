"""Game engine — runs matches between AI models via Ollama."""

import json
import time
import os
from uuid import uuid4
from copy import deepcopy
from datetime import datetime, timezone

class GameState:
    def __init__(self, player_name, opponent_name):
        self.player_name = player_name
        self.opponent_name = opponent_name
        self.turn_number = 1
        self.phase = "start"
        self.hand = []
        self.field = []
        self.opponent_field = []
        self.legend_areas = {}
        self.gig_area = []
        self.fixer_area = []
        self.eddies = 0
        self.opponent_eddies = 0
        self.deck_size = 40

    def to_json(self):
        return json.dumps({
            "player_name": self.player_name,
            "turn_number": self.turn_number,
            "phase": self.phase,
            "hand": [c["name"] for c in self.hand],
            "field": [{"name": c["name"], "power": c.get("power", 2)} for c in self.field],
            "eddies": self.eddies,
            "gigs_in_area": len(self.gig_area),
        })


class GameEngine:
    def __init__(self, ollama_url="http://192.168.1.200:11434"):
        import httpx
        self.ollama_url = ollama_url
        self.client = httpx.Client(timeout=float(os.getenv("OLLAMA_TIMEOUT", "120")))
        self.match_history = []
        self.card_win_rates = {}

    def get_deck_cards(self, deck_data):
        from card_catalog import CardCatalog
        catalog = CardCatalog()
        return [dict(catalog.lookup(entry['name']), instance_id=uuid4().hex, status='ready')
                for category in ('legends', 'units', 'gears', 'programs')
                for entry in deck_data.get(category, []) for _ in range(entry.get('count', 1))]

    def get_ai_prompt(self, state):
        hand = [c["name"] for c in state.hand]
        field = [{"name": c["name"], "power": c.get("power", 2)} for c in state.field]
        opponent_units = [{"name": c["name"], "power": c.get("power", 2)} for c in state.opponent_field]

        prompt = f"""You are playing Cyberpunk TCG. Turn {state.turn_number}, phase: {state.phase}.

Your cards in field: {[f"{c['name']} (Pwr:{c['power']})" for c in field]}
Cards in hand: {hand}
Opponent's units: {[f"{u['name']} (Pwr:{u['power']})" for u in opponent_units]}
Your eddies: {state.eddies} | Deck: {state.deck_size} | Gigs: {len(state.gig_area)}

Choose ONE action and respond ONLY with JSON:
{{"action": "play_card", "card_name": "...", "cost": 2}}
{{"action": "attack", "unit_name": "...", "target_unit": "..."}}
{{"action": "fight", "attacker": "...", "defender": "..."}}
{{"action": "steal", "gig_value": 3}}
{{"action": "pass"}}

Rules: attack with ready units, fighting compares power, programs trash after use.
Respond ONLY with the JSON, nothing else."""
        return prompt

    def get_ollama_response(self, model, prompt, max_tokens=256):
        try:
            r = self.client.post(
                f"{self.ollama_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False, "options": {"num_predict": max_tokens}},
            )
            r.raise_for_status()
            raw = r.json()["response"].strip()
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start != -1 and end != start:
                raw = raw[start:end]
            parsed = json.loads(raw)
            if not isinstance(parsed, dict) or parsed.get("action") not in {"play_card", "attack", "fight", "steal", "pass"}:
                raise ValueError("Model returned an invalid action object")
            return parsed
        except Exception as e:
            return {"action": "pass", "error": f"{type(e).__name__}: {e}"}

    def run_match(self, deck_a_text, deck_b_text, model_a="llama3:8b-instruct-q5_K_M", model_b="llama3:8b-instruct-q5_K_M", on_event=None, max_turns=24):
        """Fail closed until full effect and timing coverage is available."""
        from deck_validator import DeckValidator
        from rules_runtime import UnsupportedRulesError
        validator = DeckValidator()
        for label, text in (('A', deck_a_text), ('B', deck_b_text)):
            valid, errors, warnings = validator.validate(validator.load_deck_text(text))
            if not valid:
                raise ValueError('Deck '+label+': '+ '; '.join(errors))
        message = ('Rules-resolved matches are unavailable: card effect handlers, setup, '
                   'attack/react timing, and victory resolution are not yet implemented. '
                   'Proposal-count winners have been disabled.')
        if on_event: on_event({'type': 'match_failed', 'error': message})
        raise UnsupportedRulesError(message)

    def get_stats(self):
        if not self.match_history:
            return {"total_matches": 0}
        winners = [m["winner"] for m in self.match_history]
        a_wins = winners.count("Deck_A")
        total_dur = sum(m["duration"] for m in self.match_history)
        return {
            "total_matches": len(self.match_history),
            "deck_a_wins": a_wins,
            "deck_b_wins": len(winners) - a_wins,
            "avg_turns": round(sum(m["total_turns"] for m in self.match_history) / len(self.match_history), 1),
            "avg_match_duration": round(total_dur / len(self.match_history), 2),
        }

    def close(self):
        self.client.close()
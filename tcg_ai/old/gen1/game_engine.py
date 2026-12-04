"""Game engine — runs matches between AI models via Ollama."""

import json
import time
from datetime import datetime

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
        self.client = httpx.Client(timeout=30.0)
        self.match_history = []
        self.card_win_rates = {}

    def get_deck_cards(self, deck_data):
        cards = []
        for category in ["legends", "units", "gears", "programs"]:
            for entry in deck_data.get(category, []):
                name = entry["name"]
                count = entry.get("count", 1)
                for _ in range(count):
                    cards.append({
                        "name": name,
                        "type": category[:-1],
                        "power": self._get_power(name),
                        "cost": self._get_cost(name),
                        "status": "ready",
                    })
        return cards

    def _get_power(self, name):
        powers = {
            "Adam Smasher: Ender of Legends": 12,
            "Muamar Reyes: El Capitán": 7,
            "River Ward: Detective on the Hunt": 5,
            "Johnny Silverhand: Never Stop Fighting": 9,
            "Mantis Blades": 4,
            "Secondhand Bombus": 3,
        }
        return powers.get(name, 2)

    def _get_cost(self, name):
        power = self._get_power(name)
        if power <= 3: return 1
        if power <= 6: return 2
        return 3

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
                json={"model": model, "prompt": prompt, "stream": False},
            )
            raw = r.json()["response"].strip()
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start != -1 and end != start:
                raw = raw[start:end]
            return json.loads(raw)
        except Exception as e:
            return {"action": "pass", "description": f"Error: {e}"}

    def run_match(self, deck_a_text, deck_b_text, model_a="llama3:8b-instruct-q5_K_M", model_b="llama3:8b-instruct-q5_K_M"):
        from deck_validator import DeckValidator
        v = DeckValidator()

        deck_a = v.load_deck_text(deck_a_text)
        deck_b = v.load_deck_text(deck_b_text)

        state_a = GameState("YYR Smasher Comp", "Alt Control")
        state_b = GameState("Alt Control", "YYR Smasher Comp")
        state_a.field = self.get_deck_cards(deck_a)
        state_b.field = self.get_deck_cards(deck_b)

        match_data = {"deck_a": "YYR Smasher Comp", "deck_b": "Alt Control", "turns": []}

        for turn in range(1, 25):
            start = time.time()
            prompt = self.get_ai_prompt(state_a)
            ai_resp = self.get_ollama_response(model_a, prompt)
            action = ai_resp.get("action", "pass")
            result_text = f"{state_a.player_name} plays {ai_resp.get('card_name', 'a card')}" if action == "play_card" else f"{state_a.player_name} attacks with {ai_resp.get('unit_name', 'unit')}"
            match_data["turns"].append({"turn": turn, "player": state_a.player_name, "action": action, "duration": time.time() - start})

            prompt_b = self.get_ai_prompt(state_b)
            ai_resp_b = self.get_ollama_response(model_b, prompt_b)
            result_text_b = f"{state_b.player_name} plays {ai_resp_b.get('card_name', 'a card')}" if ai_resp_b.get("action") == "play_card" else f"{state_b.player_name} attacks with {ai_resp_b.get('unit_name', 'unit')}"
            match_data["turns"].append({"turn": turn, "player": state_b.player_name, "action": ai_resp_b.get("action"), "duration": time.time() - start})

        a_wins = len([t for t in match_data["turns"] if "YYR" in str(t.get("player")) and t.get("action") != "pass"])
        b_wins = len([t for t in match_data["turns"] if "Alt" in str(t.get("player")) and t.get("action") != "pass"])
        winner = "Deck_A" if a_wins >= b_wins else "Deck_B"

        match_data["winner"] = winner
        match_data["total_turns"] = len(match_data["turns"])
        match_data["duration"] = round(sum(t["duration"] for t in match_data["turns"]), 2)
        self.match_history.append(match_data)
        return match_data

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
            "avg_turns": round(len(self.match_history[0]["turns"]) if self.match_history else 0, 1),
            "avg_match_duration": round(total_dur / len(self.match_history), 2),
        }

    def close(self):
        self.client.close()
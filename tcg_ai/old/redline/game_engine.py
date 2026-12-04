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
        """Emit proposals as they arrive. This inherited engine does NOT resolve rules."""
        from deck_validator import DeckValidator
        v = DeckValidator()
        da, db = v.load_deck_text(deck_a_text), v.load_deck_text(deck_b_text)
        sa = GameState(da.get("name") or "Deck A", db.get("name") or "Deck B")
        sb = GameState(sa.opponent_name, sa.player_name)
        sa.field, sb.field = self.get_deck_cards(da), self.get_deck_cards(db)
        sa.opponent_field, sb.opponent_field = sb.field, sa.field
        match = {"id": uuid4().hex, "deck_a": sa.player_name, "deck_b": sb.player_name,
                 "model_a": model_a, "model_b": model_b, "turns": [], "mode": "proposal_only",
                 "status": "running", "started_at": datetime.now(timezone.utc).isoformat()}
        match["initial_states"] = {slot: {"hand": deepcopy(state.hand), "field": deepcopy(state.field),
            "opponent_field": deepcopy(state.opponent_field), "eddies": state.eddies,
            "note": "Legacy initial state; proposals are never applied."}
            for slot, state in (("A", sa), ("B", sb))}
        def emit(kind, **fields):
            if on_event:
                on_event({"type": kind, "match_id": match["id"], **deepcopy(fields)})
        started = time.monotonic()
        emit("match_started", match=match)
        try:
            for turn in range(1, max_turns + 1):
                for slot, state, model in (("A", sa, model_a), ("B", sb, model_b)):
                    state.turn_number, state.phase = turn, "proposal"
                    emit("thinking", player=state.player_name, model=model, turn=turn)
                    tick = time.monotonic()
                    response = self.get_ollama_response(model, self.get_ai_prompt(state))
                    action = response.get("action", "pass")
                    subject = response.get("card_name") or response.get("unit_name") or response.get("attacker")
                    target = response.get("target_unit") or response.get("defender")
                    description = action.replace("_", " ") + (": " + str(subject) if subject else "")
                    if target: description += " → " + str(target)
                    if action == "steal": description += " (gig value: " + str(response.get("gig_value", "unspecified")) + ")"
                    event = {"sequence": len(match["turns"]) + 1, "turn": turn, "slot": slot,
                             "player": state.player_name, "model": model, "action": action,
                             "description": description, "response": response,
                             "error": response.get("error"), "state_ref": slot,
                             "resolution": "error" if response.get("error") else "proposed_not_resolved",
                             "duration": round(time.monotonic() - tick, 3),
                             "timestamp": datetime.now(timezone.utc).isoformat()}
                    match["turns"].append(event)
                    emit("action", event=event)
            scores = {slot: sum(t["slot"] == slot and t["action"] != "pass" and not t["error"] for t in match["turns"]) for slot in ("A", "B")}
            # Preserve the original activity heuristic, but never call it a real game win.
            match.update(winner="Deck_A" if scores["A"] >= scores["B"] else "Deck_B",
                         result_basis="Non-pass proposal count; ties favor A (legacy heuristic)",
                         proposal_scores=scores, total_turns=max_turns, action_count=len(match["turns"]),
                         duration=round(time.monotonic()-started, 3), status="completed")
            self.match_history.append(match)
            emit("match_completed", match=match)
            return match
        except BaseException as exc:
            emit("match_failed", error=f"{type(exc).__name__}: {exc}")
            raise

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
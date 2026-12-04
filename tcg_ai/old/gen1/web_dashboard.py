"""Dashboard — file-backed stats (reads by app.py)."""

import json
import os
from datetime import datetime


class Dashboard:
    def __init__(self, path="/tmp/tcg_stats.json"):
        self.path = path
        self._load()

    def _load(self):
        try:
            with open(self.path) as f:
                self.data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self.reset()

    def reset(self):
        self.data = {
            "decks": [
                {"name": "YYR Smasher Comp", "wins": 0, "losses": 0},
                {"name": "Alt Control", "wins": 0, "losses": 0},
            ],
            "matches": [],
            "improvements": [],
            "total_games": 0,
        }

    def record_match(self, winner_name, duration, opponent_name=None):
        if not opponent_name:
            names = [d["name"] for d in self.data["decks"]]
            winner = names[0] if winner_name == names[0] else winner_name
            opponent_name = names[1] if winner_name == names[0] else names[0]

        for d in self.data["decks"]:
            if d["name"] == winner_name:
                d["wins"] += 1
            elif d["name"] == opponent_name:
                d["losses"] += 1

        self.data["matches"].append({
            "id": len(self.data["matches"]) + 1,
            "winner": winner_name,
            "opponent": opponent_name,
            "duration": round(duration, 2),
            "timestamp": datetime.now().isoformat(),
        })
        self.data["total_games"] += 1

        if len(self.data["matches"]) > 50:
            self.data["matches"] = self.data["matches"][-50:]

        self._save()

    def record_improvement(self, improvement):
        self.data["improvements"].append({
            **improvement,
            "timestamp": datetime.now().isoformat(),
        })
        if len(self.data["improvements"]) > 20:
            self.data["improvements"] = self.data["improvements"][-20:]
        self._save()

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.data, f)
        os.replace(tmp, self.path)

    def get_stats(self):
        return self.data
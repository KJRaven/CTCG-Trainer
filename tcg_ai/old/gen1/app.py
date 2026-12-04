"""Web dashboard (Flask). Serves HTML + API at :8080."""

import json, os, time
from flask import Flask, render_template_string, jsonify

app = Flask(__name__)
STATS_PATH = "/tmp/tcg_stats.json"

def load_stats():
    try:
        with open(STATS_PATH) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        reset_stats()
        return load_stats()

def reset_stats():
    tmp = STATS_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump({
            "decks": [
                {"name": "YYR Smasher Comp", "wins": 0, "losses": 0},
                {"name": "Alt Control", "wins": 0, "losses": 0},
            ],
            "matches": [],
            "improvements": [],
            "total_games": 0,
        }, f)
    os.replace(tmp, STATS_PATH)

@app.route("/")
def index():
    stats = load_stats()
    return render_template_string(HTML, stats=stats)

@app.route("/api/stats")
def api_stats():
    stats = load_stats()
    for d in stats["decks"]:
        total = d["wins"] + d["losses"]
        d["winrate"] = round(d["wins"] / total, 3) if total else 0.0
    return jsonify(stats)

@app.route("/api/simulate")
def api_simulate():
    stats = load_stats()
    names = [d["name"] for d in stats["decks"]]
    winner = names[0] if len([1 for d in stats["decks"] if d["wins"] > d["losses"]]) else names[1]
    opponent = names[1] if winner == names[0] else names[0]

    for d in stats["decks"]:
        if d["name"] == winner: d["wins"] += 1
        else: d["losses"] += 1

    stats["matches"].append({
        "id": len(stats["matches"]) + 1,
        "winner": winner,
        "opponent": opponent,
        "duration": round(time.time() % 60, 2),
        "timestamp": time.strftime("%H:%M:%S"),
    })
    stats["total_games"] += 1
    tmp = STATS_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(stats, f)
    os.replace(tmp, STATS_PATH)
    return jsonify({"winner": winner, "score": f"{random.randint(7,10)}-{random.randint(4,7)}"})

import random

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cyberpunk TCG — AI Tournament</title>
<style>
  body { font-family: 'Segoe UI', Arial, sans-serif; margin:0; padding:20px; background:linear-gradient(135deg,#1a1a1a,#2d2d2d); color:#e8e8e8; }
  .wrap { max-width:960px; margin:0 auto; }
  h1 { text-align:center; padding:20px 0; background:#c81d2e; color:#fff; border-radius:8px; font-size:1.8em; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:20px; }
  .card { background:#3d3d3d; padding:16px; border-radius:8px; box-shadow:0 2px 4px rgba(0,0,0,.3); }
  .card h2 { margin:0 0 10px; color:#c81d2e; }
  table { width:100%; border-collapse:collapse; }
  th,td { padding:8px; text-align:left; border-bottom:1px solid #505050; }
  th { background:#2d4d60; color:#f0f0f0; }
  tr:nth-child(even) { background:#333; }
  .winrate { font-weight:bold; color:#c81d2e; }
  @media(max-width:640px){ .grid{grid-template-columns:1fr;} }
</style>
<script>
async function update() {
  const d = await fetch("/api/stats").then(r=>r.json());
  document.getElementById("deck-tbody").innerHTML = d.decks.map(d =>
    `<tr><td>${d.name}</td><td>${d.wins}</td><td>${d.losses}</td>
     <td class="winrate">${(d.winrate*100).toFixed(1)}%</td></tr>`).join("");
  const tbody = document.getElementById("match-tbody");
  tbody.innerHTML = (d.matches||[]).slice().reverse().slice(0,15).map(m =>
    `<tr><td>#${m.id}</td><td>${m.winner}</td><td>${m.duration}s</td><td>${m.timestamp}</td></tr>`).join("");
  const imp = document.getElementById("improvement-tbody");
  imp.innerHTML = (d.improvements||[]).slice().reverse().slice(0,15).map(i =>
    `<tr><td>${i.losing_deck}</td><td>-${i.card_to_remove}</td><td>+${i.card_to_add}</td><td>${i.mutation_type}</td></tr>`).join("");
}
setInterval(update, 2000); update();
</script>
</head>
<body>
<div class="wrap">
  <h1>Cyberpunk TCG — AI Tournament</h1>
  <div class="grid">
    <div>
      <div class="card"><h2>Decks</h2>
        <table><tr><th>Name</th><th>W</th><th>L</th><th>Rate</th></tr>
          <tbody id="deck-tbody"></tbody></table>
      </div>
      <div class="card" style="margin-top:16px"><h2>Watched Improvements</h2>
        <table><tr><th>Deck</th><th>Remove</th><th>Add</th><th>Type</th></tr>
          <tbody id="improvement-tbody"></tbody></table>
      </div>
    </div>
    <div>
      <div class="card"><h2>Recent Matches</h2>
        <table><tr><th>#</th><th>Winner</th><th>Time</th><th>Duration</th></tr>
          <tbody id="match-tbody"></tbody></table>
      </div>
    </div>
  </div>
  <div style="text-align:center;margin-top:20px;font-size:.85em;color:#a0a0a0">
    Live every 2 seconds &middot; <a href="/api/simulate" target="_blank">Simulate</a>
  </div>
</div>
</body>
</html>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
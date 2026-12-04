"""
Cyberpunk TCG — Tournament Runner
Orchestrates deck validation, AI match loops, and dashboard updates.
Uses Huihui-Qwen3-Coder-30B (watcher) + llama3:8b-instruct-q5_K_M (players).
"""

import json
import os
import argparse
import time
import httpx
from datetime import datetime
from deck_validator import DeckValidator
from game_engine import GameEngine
from web_dashboard import Dashboard


def check_deck_improvement(game_log, watcher_model="Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated-i1-GGUF:q4_K_M"):
    """Send game result to Huihui for analysis and return recommended card swap."""
    prompt = f"""You are the deck optimizer in Cyberpunk TCG. Analyze this game log and tell the losing deck what card to swap out or mutate.

Game Log: {game_log}
Player A (YYR Smasher Comp) vs Player B (Alt Control)

Respond in JSON:
{{"winner": "A" or "B", 
  "losing_deck": "YYR Smasher Comp" or "Alt Control",
  "card_to_remove": "card name",
  "card_to_add": "card name",
  "mutation_type": "swap" | "remove" | "add",
  "reason": "explanation"
}}"""

    r = httpx.post(
        os.getenv("OLLAMA_URL", "http://192.168.1.200:11434").rstrip("/") + "/api/generate",
        json={"model": watcher_model, "prompt": prompt, "stream": False},
        timeout=float(os.getenv("OLLAMA_TIMEOUT", "120")),
    )
    r.raise_for_status()
    result = r.json()["response"]

    start = result.find("{")
    end = result.rfind("}") + 1
    if start != -1 and end != start:
        result = result[start:end]
    return json.loads(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--matches", type=int, default=20)
    parser.add_argument("--turns", type=int, default=24)
    parser.add_argument("--skip-watcher", action="store_true")
    args = parser.parse_args()
    if args.matches < 1 or args.turns < 1:
        parser.error("matches and turns must be positive")
    print("Starting Cyberpunk TCG Tournament...")

    # Initialize subsystems
    validator = DeckValidator()
    engine = GameEngine(ollama_url=os.getenv("OLLAMA_URL", "http://192.168.1.200:11434").rstrip("/"))
    dashboard = Dashboard()

    # Watcher model (biggest, smartest)
    watcher_model = "Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated-i1-GGUF:q4_K_M"

    deck_a_text = """# YYR Smasher Comp
// Legends (3)
1 Muamar Reyes: El Capitán
1 River Ward: Detective on the Hunt
1 Adam Smasher: Ender of Legends
// Units (14)
3 Secondhand Bombus
3 Dexter DeShawn: One Last Chance
3 Meredith Stout: Stone Cold Corpo
2 Rockn' Rockerboy
3 Johnny Silverhand: Never Stop Fighting
// Gears (18)
3 Mandibular Upgrade
3 Mantis Blades
3 Adrenaline Converter
2 Arasaka Emergency Radioport
3 Satori: Sword of Saburo
3 Zetatech Faceplate
1 Gorilla Arms
// Programs (8)
2 Detonate
2 Safety Override
1 Live with the Aftermath
3 Bootleg Black Sapphire Show"""

    deck_b_text = """# Alt Control
// Legends (3)
1 Alt Cunningham: Soulkiller Architect
1 Hanako Arasaka: Daughter of the Emperor
1 Jackie Welles: Pour One Out For Me
// Units (10)
1 Mox Inciters
2 Valentino Street Racer
2 Pepe Najarro: Working Doubles
2 Lizzy Wizzy: Delicate Weapon
2 Maman Brigitte: Spirit of Death
1 Placide: Voodoo Sentinel
// Programs (30)
2 Floor It
3 Peace Offering
3 Trust No One
3 Take Control
3 Three Mouths, One Desire
2 Chrome Reverie
3 Nocturne OP55 N1
3 Pyramid Song
2 Memory Relapse
3 Les Élémens
3 Towerfall"""

    # Validate both decks
    deck_a = validator.load_deck_text(deck_a_text)
    valid_a, errors_a, warnings_a = validator.validate(deck_a)
    print(f"Deck A (YYR Smasher): {'✓ Valid' if valid_a else '✗ Invalid'}")
    if errors_a: print(f"  Errors: {errors_a}")
    if warnings_a: print(f"  Warnings: {warnings_a}")

    deck_b = validator.load_deck_text(deck_b_text)
    valid_b, errors_b, warnings_b = validator.validate(deck_b)
    print(f"Deck B (Alt Control): {'✓ Valid' if valid_b else '✗ Invalid'}")
    if errors_b: print(f"  Errors: {errors_b}")
    if warnings_b: print(f"  Warnings: {warnings_b}")

    # Run matches
    num_matches = args.matches
    if not valid_a or not valid_b:
        engine.close()
        raise ValueError("Deck validation failed; no matches started")
    dashboard.add_decks([deck_a["name"], deck_b["name"]])
    model_a, model_b = "llama3:8b-instruct-q5_K_M", "llama3:8b-instruct-q5_K_M"

    try:
        for i in range(num_matches):
            print(f"\nMatch {i+1}/{num_matches} — {model_a} vs {model_b}")
            start = time.time()
            result = engine.run_match(deck_a_text, deck_b_text, model_a, model_b,
                                      on_event=dashboard.handle_event, max_turns=args.turns)
            elapsed = time.time() - start

            winner_name = "YYR Smasher Comp" if result["winner"] == "Deck_A" else "Alt Control"
            opponent_name = "Alt Control" if winner_name == "YYR Smasher Comp" else "YYR Smasher Comp"
            print(f"  Heuristic leader (not a rules-resolved win): {winner_name}, Duration: {elapsed:.2f}s")

            dashboard.record_match(winner_name, result["duration"], opponent_name, match_data=result)

            # Let Huihui review and recommend changes
            if not args.skip_watcher:
                try:
                    improvement = check_deck_improvement(json.dumps(result), watcher_model)
                    if not isinstance(improvement, dict):
                        raise ValueError("Watcher response must be a JSON object")
                    improvement["match_id"] = result["id"]
                    dashboard.record_improvement(improvement)
                    print(f"  Watcher suggestion: {improvement}")
                except Exception as exc:
                    dashboard.record_improvement({"match_id": result["id"], "error": str(exc)})
                    print(f"  Watcher failed; continuing: {exc}")

    finally:
        engine.close()
    # Summarize
    stats = engine.get_stats()
    print(f"\n🏆 Tournament Complete")
    print(f"  Total matches: {stats['total_matches']}")
    print(f"  YYR Smasher wins: {stats['deck_a_wins']}")
    print(f"  Alt Control wins: {stats['deck_b_wins']}")
    print(f"  Avg match duration: {stats['avg_match_duration']}s")
    print(f"  Dashboard data saved to {dashboard.path}")


if __name__ == "__main__":
    main()
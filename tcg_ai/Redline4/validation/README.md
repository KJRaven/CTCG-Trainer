# Release validation

- 40 automated tests passed, including construction constraints, multi-card turns, hidden information, combat, triggers, program handlers, model error handling, full search and replay.
- 24 varied legal-deck matchups completed and reproduced their winners through deterministic replay.
- Dashboard API start/status/deck export completed an eight-game offline run.
- JavaScript syntax check passed. Full browser rendering could not be verified because the available browser process could not start in this environment.
- Ollama HTTP protocol tested against a local mock server. No real model inference or tournament competitiveness is claimed.

The example transcript is an offline heuristic game, not evidence of a competitive deck. Replay it from the project folder with `python run_tournament.py --replay validation/example_match.json`.

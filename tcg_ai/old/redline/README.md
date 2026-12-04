# REDLINE — AI move viewer

Replace the six project files with the matching files in this folder. Keep all files together; names must be app.py and web_dashboard.py (without upload suffixes).

## Start

Use Python 3.10 or later. In the project folder:

    python -m pip install -r requirements.txt
    python app.py

In a second terminal, in the same folder:

    python run_tournament.py

Visit http://localhost:8080 and open **AI moves**. Both processes must use the same TCG_STATS_PATH on the same host, or the same shared file mount.

The defaults preserve your setup: Ollama at http://192.168.1.200:11434 and stats at /tmp/tcg_stats.json. Your existing player and watcher model names remain in run_tournament.py. Ensure those models are installed on your Ollama server.

For Windows, optionally set this in BOTH PowerShell terminals before starting:

    $env:TCG_STATS_PATH = "$PWD\data\tcg_stats.json"

Optional configuration:

- TCG_STATS_PATH: shared stats filename; parent directories are created by the runner.
- OLLAMA_URL: Ollama server URL.
- OLLAMA_TIMEOUT: response timeout in seconds (default 120).
- PORT: dashboard HTTP port (default 8080).

Short run:

    python run_tournament.py --matches 1 --turns 2 --skip-watcher

## Viewer

- Existing black/crimson overview, leaderboard, matrix and archive remain.
- AI moves shows who is awaiting a response, then each proposed action as it arrives (dashboard polls every two seconds).
- Card names, attackers, targets, model identity, response time and errors are preserved.
- Expand an action for its complete parsed model response and initial engine snapshot.
- Select a completed match, filter actions, or disable Follow latest to inspect older actions.
- Watcher suggestions and errors are displayed; suggestions are not automatically applied.
- Pause updates only pauses the browser feed, not the runner.
- Export results includes retained move logs.

## Important simulation limitation

Your original engine does not apply moves, resolve card effects, draw hands, or implement Cyberpunk TCG rules. It places all cards on the field, requests proposals, and awards a heuristic result to the player with more non-pass proposals (ties favor A). This release preserves that behavior and labels it explicitly; it is an instrumented proposal engine, not a rules-complete simulator. A model-proposed action is not proof of a legal or executed move. These rankings cannot establish the strongest legal deck.

The parser now preserves deck titles and the first Legend. Structural validation runs before matches. RAM legality remains unverified without card metadata. Watcher advice may be invalid and is never applied automatically.

## Data and compatibility

Existing stats are loaded without deleting history. New sessions have unique IDs and full logs. Old records without moves display a clear message; missing history cannot be recovered. Retention is 50 matches and 20 recommendations. Back up or export results before a long run. Use only ONE tournament runner per stats file. The web server is read-only. Invalid JSON is not silently overwritten; restore a backup or choose a new stats path if startup reports corruption.

A restarted runner marks a previously running session interrupted. While an existing runner is stuck or disconnected, the dashboard's source timestamp indicates how recently it wrote; a connected file feed does not guarantee the engine is still alive.

## Verification

    python -m unittest -v

Tests use mocked AI replies; they do not require Ollama. They cover parser correctness, live engine→recorder→Flask updates, completed logs, errors, retention, compatibility and watcher failure recovery. Actual calls to your private Ollama server must be verified on your network. Browser rendering was not visually verified in the build environment.

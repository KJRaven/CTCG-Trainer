# CTCG-Trainer

AI powered framework for determining the best strategies and deck for the Cyberpunk Trading Card Game (CTCG).

The current, maintained code is **Redline4** in [`tcg_ai/Redline4`](tcg_ai/Redline4). It is a local game simulator plus a deck-search loop: two agents (local Ollama models, or a built-in offline heuristic bot) play full games, and the search proposes legal one-card swaps and keeps the ones that score better. `tcg_ai/old/` holds earlier prototypes (`gen1`, `redline`, `redline2`, `redline3`) kept for reference only; they are not covered by these instructions.

> **Scope:** Redline4 implements **55 of the 152 cards** in the supplied catalog. Decks that contain unsupported cards are rejected by the validator before any game is played. See [`CARD_SUPPORT.md`](tcg_ai/Redline4/CARD_SUPPORT.md) and the [Redline4 README](tcg_ai/Redline4/README.md) for rules enforcement, search method and limitations.

## Prerequisites

| Requirement | Needed for | Notes |
|---|---|---|
| Python **3.11+** | everything | Developed against 3.11+; the test suite and offline run were verified on Python 3.13. On Windows, install it with the Python launcher (`py`). |
| `pip` and the `venv` module | everything | On Debian/Ubuntu: `sudo apt install python3-venv`. |
| [Flask](https://flask.palletsprojects.com/) 3.x | dashboard | Installed automatically from `requirements.txt` (`Flask>=3.0,<4`). It is the only third-party dependency. |
| [Ollama](https://ollama.com/) | AI play only | **Not bundled and not needed** for the offline smoke test. You choose which models to run; there is no required model. |

### Which Ollama models?

Redline4 works with any model you have pulled into Ollama. It asks the model for short JSON choices, so an instruction-following model works best. You enter the **exact name, including tag** as shown by `ollama list`.

- The CLI defaults to `llama3:8b-instruct-q5_K_M` for both players (`ollama pull llama3:8b-instruct-q5_K_M`), but you can pass any installed model with `--model-a` / `--model-b`.
- The same model can play both sides, or you can use two different models, on one Ollama server or two.
- The adapter requests a 16,384-token context window, so choose a model/hardware combination that can handle that.

## Install and run the dashboard

All commands run from `tcg_ai/Redline4`.

```sh
git clone https://github.com/KJRaven/CTCG-Trainer.git
cd CTCG-Trainer/tcg_ai/Redline4
```

**Linux / macOS**

```sh
sh start.sh
```

**Windows:** double-click `start.bat`, or in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Both start scripts create a `.venv`, install Flask, and run `app.py`. Then open **http://127.0.0.1:5000** and keep the terminal open. The dashboard listens on all interfaces by default; see [Security](#security-read-before-exposing-the-dashboard) to set a password or restrict it to localhost. Run output is written to `tcg_ai/Redline4/runs/<timestamp>/` (git-ignored).

### First run: offline smoke test (no Ollama needed)

1. In the dashboard choose **Offline smoke test**.
2. Set search rounds to 1 and both game counts to 4, then start.
3. A finished run shows a ranking and a downloadable `best_deck.txt`.

### Playing with Ollama models

1. Install Ollama, start it, and pull your models (`ollama pull <model>`). Check them with `ollama list`.
2. In the dashboard enter the Ollama URL (default `http://localhost:11434`) and the exact model name for each player. **List installed models** queries `/api/tags` to confirm names.
3. Select **Two local models**.
4. Paste deck lists or load `.txt` files (examples in `decks/`), click **Validate**, and continue once both decks show `ready: true`.
5. Start the search. Default settings can mean hundreds of games and many thousands of model requests, so begin with a short run.

If Ollama runs on another machine, use its address, e.g. `http://192.168.1.200:11434`. That Ollama server must be configured separately to accept network connections (for example by setting `OLLAMA_HOST`).

## Command line

From `tcg_ai/Redline4`, using the virtualenv created above (`.venv/bin/python` on Linux/macOS, `.\.venv\Scripts\python.exe` on Windows):

```sh
# Validate two decks without playing
.venv/bin/python run_tournament.py --validate-only --deck-a decks/starter_1.txt --deck-b decks/starter_2.txt

# Offline integration run (heuristic bots; not competitive evidence)
.venv/bin/python run_tournament.py --mode heuristic --rounds 1 --games 4 --final-games 4

# Search with local models
.venv/bin/python run_tournament.py --model-a MODEL_A --model-b MODEL_B \
  --url-a http://localhost:11434 --url-b http://localhost:11434 \
  --deck-a decks/starter_1.txt --deck-b decks/starter_2.txt \
  --rounds 5 --games 8 --final-games 16

# Replay a recorded match without calling a model
.venv/bin/python run_tournament.py --replay runs/RUN_ID/matches/MATCH_ID.json
```

**Note:** the CLI's default `--url-a` / `--url-b` is `http://192.168.1.200:11434` (the author's LAN server). Always pass `--url-a` and `--url-b` explicitly, e.g. `http://localhost:11434`. Use multiples of four for game counts so seat/model assignments stay balanced. Run `run_tournament.py --help` for all options (`--seed`, `--timeout`, `--change-legends`, `--output`).

## Tests

```sh
cd tcg_ai/Redline4
.venv/bin/python -m unittest discover -s tests -v
```

The suite (about 490 tests, including the dashboard security tests) passes in about 20 seconds and does not need Ollama. Run it from `tcg_ai/Redline4` with `python -m unittest discover -s tests` after `pip install -r requirements.txt`.

## Security: read before exposing the dashboard

**By default the dashboard listens on all network interfaces (`0.0.0.0:5000`) with no login**, so any device that can reach your machine can use it. On startup it prints a warning saying so. Anyone who can reach the port can start runs, make your machine send requests to the Ollama URL they supply, and download saved runs. A check that rejects browser requests with a foreign `Origin` header is the only other protection.

Choose one of these:

- **Require a password:** set `REDLINE_TOKEN` (at least 12 characters) before starting. Every request then needs it: browsers show a sign-in prompt (any username, token as the password) and scripts can send `Authorization: Bearer <token>`. The comparison is constant-time.

  ```sh
  REDLINE_TOKEN='a-long-random-secret' python app.py
  # PowerShell: $env:REDLINE_TOKEN='a-long-random-secret'; python app.py
  ```

- **Localhost only:** `python app.py --host 127.0.0.1` (or `REDLINE_HOST=127.0.0.1`). Foreign `Host` headers are then rejected too (DNS-rebinding guard).
- **Otherwise:** use it only on a trusted private network, or block inbound port 5000 with your OS firewall.

`--port` / `REDLINE_PORT` change the port. Traffic is plain HTTP, so the token is sent unencrypted; for untrusted networks use an SSH tunnel or TLS reverse proxy, and never port-forward it or deploy it on a public host. Treat the token like a password.

API keys (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) are read only from environment variables on the host. They are never entered in the UI, stored, or returned by any endpoint; a test covers this.

## Deployment

There is no production deployment story: Redline4 is a single-user local research tool using Flask's built-in development server, with run data stored as files on disk (`runs/`) and no database. The supported setup is "install and run locally" as described above. Closing the Python process stops any active search; finished files remain, but interrupted searches cannot be resumed.

## Troubleshooting

- **`Setup failed` on Windows:** install Python 3.11+ with the launcher and retry `start.bat`.
- **`ensurepip` / venv errors on Linux:** install `python3-venv`.
- **Model not found:** copy the name exactly from `ollama list`, including the tag.
- **Deck rejected as unsupported:** it contains cards not yet implemented; the validator lists them. Use the decks in `decks/` as a starting point.
- **Port 5000 in use:** pass `--port 5001` (or set `REDLINE_PORT`), or stop the other service.
- **Invalid-response stops:** after three invalid or truncated model replies the run stops by design; try a stronger model or longer timeout.

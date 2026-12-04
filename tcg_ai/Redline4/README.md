# Redline — local Cyberpunk TCG deck laboratory

This release runs complete games, imports and validates starting decks, connects two local Ollama models, automatically proposes legal one-card swaps, compares candidates, and exports a ranked deck list with match transcripts.

**Scope: 151 implemented cards out of the supplied 152-card catalog.** The one remaining card, Rebecca: Having a Moment, is a text-less promo and is rejected. Unsupported cards are rejected before playing, even when their real-game deck is legal. The included starter decks are legal under the pinned construction rules and use implemented cards. They are test starting points, not established tournament-winning lists. The original imported example decks may contain unsupported cards; the validator lists them explicitly.

The engine uses the publisher's comprehensive rules revision of **October 29, 2026**, and the supplied card catalog snapshot. It does not automatically certify future formats, bans or errata. See `rules_provenance.json` and `CARD_SUPPORT.md`. Having card text in JSON does **not** mean its effect is implemented.

## Run on Windows

1. Install Python **3.11 or newer**, including the Python launcher. Extract this entire ZIP to a normal writable folder.
2. Double-click **`start.bat`**. It creates `.venv`, installs Flask, then runs `app.py`. Keep the terminal open.
3. Open **http://127.0.0.1:5000**.
4. For an immediate check, choose **Offline smoke test**, set search rounds to 1 and both game counts to 4, and start. No model installation is needed for this mode.
5. For AI play, start your existing Ollama service. Enter its URL and the exact model name for each player. **List installed models** checks `/api/tags`. You may use two different models on one Ollama service or two separate services. Select **Two local models**.
6. Paste deck lists or choose `.txt` files; click **Validate**. You need `ready: true` for both decks. Then start the search.

Ollama and model weights are not bundled. Use `ollama list` to see your installed names; copy them exactly, including tags. If Ollama is already running, do not start another instance. For a service on another PC, enter its reachable LAN address, such as `http://192.168.1.200:11434`, and configure that service's access separately. The dashboard itself listens on all interfaces by default; set `REDLINE_TOKEN` for a login or `--host 127.0.0.1` for localhost only (see the top-level README's Security section).

### Claude or OpenAI instead of Ollama

Pick **AI provider** in the dashboard, or use `python run_tournament.py --mode claude|openai`. Keys are read only from environment variables and are never stored: set `ANTHROPIC_API_KEY` (Claude, default model `claude-sonnet-5-5`) or `OPENAI_API_KEY` (OpenAI; set the model with `--model-a/--model-b`, the Model box, or `OPENAI_MODEL`). Install the SDK you use: `pip install anthropic` and/or `pip install openai`. Cloud runs make many calls and are billed to your account; start with few rounds and games.

Manual PowerShell alternative, from the extracted folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Linux/macOS: install Python and venv support, then run `sh start.sh` and open the same URL.

## How rules are enforced

Models receive their own hand, public information, current effects and an enumerated **legal-action menu**. Face-down Legends, rival hands and deck order are hidden. Revealed sales are retained as public information. Card instance IDs are opaque. Models choose an action ID; they cannot set stats, change costs, draw arbitrary cards or mutate state.

The engine validates every choice and applies it transactionally, checks card/die conservation, then produces the next menu. It keeps asking for choices through the same turn, allowing multiple card plays, payments, attacks and reactions until the player ends the turn. Selling for turn and Calling have their specific per-turn limits. Effect selling follows current rule 11.12.2.2: it is not the Sell for Turn action and does not consume that allowance.

Setup, mulligans, asymmetric first-turn resources, Gig rolls, RAM, payments, Lag, reaction windows, Blocker, Quick Programs, fight outcomes, equipment, pending trigger ordering, Gig theft, deck-out and overtime are resolved in code. Conditional trigger checks happen at resolution. Fight losers are defeated before fight-trigger effects resolve. Gigs are stolen by count based on power, independently of their face values.

If a model repeatedly returns invalid JSON/choices, the run stops with an error. It never silently passes or awards a win. Turn/action limits and cancellation produce incomplete/unscored games, not fabricated winners. A game failure stops the search so the failure cannot contaminate ranking.

This architecture constrains agents to the implemented rules, but tests are not a proof that no engine bug exists. Preserve an unexpected game's transcript and replay it when investigating.

## Automatic deck improvement

- Validate each imported deck, each candidate, and both decks **again before every game**: exactly three differently named Legends; 40–50 main-deck cards; at most three copies; color RAM limits; snapshot Standard eligibility; implemented effects.
- Evaluate the two incumbents. Select the weaker deck (deck A on a tie).
- Generate legal single-card replacements. Legends stay fixed by default; uncheck the setting to let the search change them. RAM is rechecked after every Legend swap. Deck size stays at the imported size; this search does not add/remove slots or exhaustively explore multi-card swaps.
- Present a sample of up to 40 unseen legal swaps, including card costs and effect text, to the losing side's model. It chooses a proposal.
- Test that proposal against the incumbent's opponent with the same seed list and seat/model schedule. Alternate seats and rotate both models between decks, so one model is not permanently identified with one deck. Use multiples of four games for balanced assignments.
- Keep a change only when its observed comparison score is strictly higher. No statistical significance is implied by a small improvement.
- Finally, evaluate **every tested candidate and both originals** against both frozen starting decks using new seed values. Export the highest-scoring deck, exact quantities, ranking, scores and descriptive uncertainty intervals.

This finds the **best tested deck in this run's supported pool, candidate set, models and baseline opponents**, not a mathematically proven global best deck. Final ranking also involves selection and limited opponent coverage. Larger samples, different seeds and more diverse imported opponents improve the evidence. Descriptive Wilson-style intervals are not guarantees, especially with correlated self-play and repeated comparisons. The models' weights are not trained: the changing objects are deck lists.

Default settings may produce hundreds of games and many thousands of model requests. Completion time depends heavily on local hardware/model speed. Start with a short run; increase samples for meaningful comparisons. The adapter requests a 16,384-token context and short JSON output. Large boards can need more context; invalid/truncated responses stop the run after three attempts. A stop request waits for the current decision, including retries, to finish.

## Outputs and replays

`runs/<timestamp>/` contains:

- `run_config.json`: starting decks, search settings, model names.
- `status.json`: progress, all changes, comparison results and final ranking.
- `candidates/*.json`: tested deck variants.
- `matches/*.json`: complete decision sequences, seeds, model names, state hashes and result reasons.
- `best_deck.txt`: importable final deck list; `best_deck.json`: final evaluation and quantities.

Use the dashboard to view saved runs and download the winning deck/results. A browser refresh does not stop a run. Closing the Python process does stop it; existing files remain, but automatic resume of an interrupted search is not implemented. Start a new run from any exported candidate. Model endpoints/timeouts can be entered again; no credentials are required by this adapter.

```powershell
# CLI model search (replace MODEL_A and MODEL_B with installed names)
.\.venv\Scripts\python.exe run_tournament.py --model-a MODEL_A --model-b MODEL_B --deck-a decks/starter_1.txt --deck-b decks/starter_2.txt --rounds 5 --games 8 --final-games 16

# Offline integration run; not competitive deck evidence
.\.venv\Scripts\python.exe run_tournament.py --mode heuristic --rounds 1 --games 4 --final-games 4

# Validate without playing
.\.venv\Scripts\python.exe run_tournament.py --validate-only --deck-a decks/starter_1.txt --deck-b decks/starter_2.txt

# Replay recorded decisions without calling a model
.\.venv\Scripts\python.exe run_tournament.py --replay runs/RUN_ID/matches/MATCH_ID.json

# Automated regression checks
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Replays require the matching engine/rules version and catalog checksum. State hashes verify every recorded decision. Replay is deterministic; independently asking a model again need not reproduce its choices.

## What remains outside this release

- Rebecca: Having a Moment has no published rules text and stays unsupported.
- Establish tournament competitiveness against a broad current metagame with strong local-model play and larger independent samples.
- Support formats/errata beyond the pinned snapshot, automatic interrupted-search resume, multi-card mutations and exhaustive deck-size/combination search.
- Run with your installed local models. Development checks used heuristic agents and a mock Ollama HTTP service; no benchmark from your models is claimed.

The package is an independent research tool, not an official game product. Card data and rules remain the rights of their respective owners. No model weights are included.

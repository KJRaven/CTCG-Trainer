# Redline rules foundation — partial implementation

This package is NOT a complete playable simulator. Do not replace a working installation expecting completed rules support.

Includes the unchanged 152-card catalog from November 9, 2026; card_catalog.py resolves names and aliases; deck_validator.py checks catalog Standard legality, types, positive counts, distinct Legend base names, 40–50 main cards, three-copy limits and per-color RAM. Format legality is a snapshot, not a live guarantee. Card-specific deck-building exceptions remain unimplemented.

rules_runtime.py supplies a transactional decision loop: expose a backend-provided legal action menu, accept only an action ID, validate and apply on a copy, check invariants, repeat. It neither assumes one action ends a turn nor treats invalid model responses as passes. This loop needs a complete rules backend and is not connected to the legacy Ollama runner.

game_engine.py uses catalog statistics and explicitly refuses matches rather than reporting proposal counts as victories. All card effect implementations in the source JSON are null. This patch does not implement those effects. Existing UI and tournament integration need adaptation for blocked matches.

Research: https://cyberpunktcg.com/comprehensive-rules
Sections 3.20 and 7.3 establish RAM and deck composition; 8.9–8.12 allow repeated main actions with once-per-turn selling/calling. Sections 9 and 10 require attack/react ordering and effect resolution. Indexed rules show September 1, 2026; full latest document retrieval was unavailable, so current revision coverage is not certified.

Remaining: complete latest rules retrieval, setup and mulligans, hidden observations, Eddie payment selection, Legend calling, gig selection/rolls, attacks and reactions, triggers, replacement/continuous effects, all 152 card handlers, end-turn cleanup, victory/overtime, replay and UI integration. Do not use a language model as the authoritative effect resolver.

Verification: python -m unittest test_rules -v passes four tests (catalog, duplicate Legends, repeated decisions, invalid action rollback). Existing full integration suite fails: proxy dependency missing and assertions tied to former proposal-only behavior. No live Ollama match tested.

## Continued implementation
setup_state.py now implements validated deck setup, randomized first-player chooser, first/second choice, randomized hidden Legends, initial spent Legends, six-card hands and ordered optional mulligans. Observations conceal opposing hands and all face-down Legend identities. Seeded randomness permits reproducing setup tests.

turn_state.py adds isolated main-phase payment, once-per-turn selling, repeated card plays, Gear attachment and rollback. Its explicit vanilla support covers Rockn' Rockerboy and Mantis Blades only; it is a component test harness, NOT a complete gameplay backend. Do not use it with arbitrary live continuous/triggered effects. Call, attack, start/end triggers, effect dispatch and complete matches remain unfinished.

Focused test command: python -m unittest test_rules test_setup test_turn -v
Ten tests pass. Includes actual two-card plays in one main phase, rejected invalid payment without mutation, once-per-turn sell enforcement, unsupported effect exclusion, setup and hidden information. Full runner/UI integration is still not implemented. Prior completeness limitations remain in force.

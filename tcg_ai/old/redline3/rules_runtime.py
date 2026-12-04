"""Validated decision loop for a rules backend; no LLM-authored mutations."""
from copy import deepcopy
import json

class UnsupportedRulesError(RuntimeError): pass
class AgentDecisionError(RuntimeError): pass

def run_decisions(backend, choose, emit=lambda event: None, max_actions=1000):
    """Backend owns timing, legal choices, effects and victory. Limit aborts, never passes."""
    for sequence in range(max_actions):
        if backend.finished:
            return backend.result()
        player = backend.decision_player()
        actions = backend.legal_actions(player)
        if not actions:
            raise UnsupportedRulesError('Backend produced no legal decision before termination')
        options = {str(i): deepcopy(a) for i, a in enumerate(actions)}
        prompt = json.dumps({'instruction': 'Choose one legal action ID. Return only {"action_id":"..."}. You will be asked again after resolution; one action does not end a turn.', 'observation': backend.observe(player), 'legal_actions': options})
        selected = None
        for attempt in range(3):
            response = choose(player, prompt)
            if isinstance(response, dict) and set(response) == {'action_id'} and isinstance(response['action_id'], str) and response['action_id'] in options:
                selected = options[response['action_id']]; break
        if selected is None: raise AgentDecisionError('Three invalid choices; match aborted without declaring a winner')
        candidate = deepcopy(backend)
        candidate.validate(player, selected)
        candidate.apply(player, selected)
        candidate.check_invariants()
        backend = candidate
        emit({'sequence': sequence+1, 'player': player, 'action': selected, 'resolution': 'resolved'})
    raise AgentDecisionError('Action budget exceeded; match incomplete, no winner')

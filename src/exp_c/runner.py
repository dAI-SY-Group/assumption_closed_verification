"""Paired, deterministic policy evaluations and post-hoc bounded-model oracle."""
from __future__ import annotations
from dataclasses import dataclass, field
from copy import deepcopy
from time import perf_counter
from collections import Counter

from exp_a.planner import qualify
from exp_a.reference import gold_portfolios, gold_qualification
from .service import HiddenService, current_case, accepted_from, refutation_from
from .policies import choose

POLICIES = ('impact_greedy', 'joint_portfolio')


def ceiling(case: dict, service: HiddenService) -> dict:
    """Clairvoyant post-hoc lower bound on attempted effort, NOT a runnable policy.

    Uses Experiment A's independently written all-subsets / reachable-trace
    reference. This computation is deliberately insulated from the policies.
    It knows which scripted proofs would succeed and can choose an optimal
    final viable set without paying unsuccessful exploratory attempts.
    """
    if gold_qualification(case) == 'model_relative_supported':
        return {'attainable': True, 'clairvoyant_min_cost_units': 0.,
                'n_viable_portfolios': 1}
    good = [a for a in case['actions'] if a['status'] == 'available' and
            service.result_for(a)['outcome'] == 'proved']
    hypothetical = deepcopy(case)
    hypothetical['actions'] = good
    gold = gold_portfolios(hypothetical)
    complete = gold['portfolios']
    if not complete:
        return {'attainable': False, 'clairvoyant_min_cost_units': None,
                'n_viable_portfolios': 0}
    byid = {a['id']: service.result_for(a)['actual_cost_units'] for a in good}
    cost = min(sum(byid[aid] for aid in p['actions']) for p in complete)
    return {'attainable': True, 'clairvoyant_min_cost_units': round(cost, 3),
            'n_viable_portfolios': len(complete)}


def run_policy(case: dict, policy: str, service: HiddenService) -> tuple[dict, list[dict]]:
    if policy not in POLICIES: raise ValueError(policy)
    start = perf_counter()
    attempted: set[str] = set()
    proved: set[str] = set()
    records: list[dict] = []
    counterexamples: list[dict] = []
    history: list[dict] = []
    stop_reason = ''
    max_attempts = len(case['actions'])
    for step in range(max_attempts + 1):
        view = current_case(case, attempted, proved, records, counterexamples)
        current = qualify(view)
        if current['verdict'] == 'model_relative_supported':
            stop_reason = 'evidence_qualified_model_relative_claim'
            break
        if step == max_attempts:
            stop_reason = 'all_candidate_attempts_exhausted'
            break
        target, choice = choose(view, policy)
        if target is None:
            stop_reason = choice['decision']
            break
        if target in attempted: raise AssertionError('Policy repeated an exhausted proof attempt')
        action = next(a for a in case['actions'] if a['id'] == target)
        # The verification server is the ONLY way a strategy learns an outcome.
        result = service.result_for(action)
        attempted.add(target)
        if result['outcome'] == 'proved':
            proved.add(target)
            records.append(accepted_from(action, result))
        elif result['outcome'] == 'refuted':
            counterexamples.extend(refutation_from(action, result))
        event = {'case_id': case['id'], 'policy': policy, 'step': step + 1,
                 'action_id': target, 'action_kind': action['kind'],
                 'estimated_cost_units': action['estimated_cost'],
                 **result, 'selection': choice}
        history.append(event)
    else:
        raise AssertionError('Loop did not halt')
    final = current_case(case, attempted, proved, records, counterexamples)
    verdict = qualify(final)
    independent = gold_qualification(final)
    if verdict['verdict'] != independent:
        raise AssertionError('Evidence qualification does not match independent reference')
    cost = round(sum(e['actual_cost_units'] for e in history), 3)
    row = {
        'case_id': case['id'], 'family': case['family'], 'cohort': 'curated' if case['id'].startswith('E') else 'generated',
        'policy': policy, 'n_actions': len(case['actions']),
        'initial_verdict': gold_qualification(case),
        'final_verdict': verdict['verdict'], 'reference_final_verdict': independent,
        'claim_false_accept': (verdict['verdict'] == 'model_relative_supported' and independent != 'model_relative_supported'), 'n_attempts': len(history),
        'n_acquired_proofs': len(proved), 'n_refuted': sum(e['outcome']=='refuted' for e in history),
        'n_inconclusive': sum(e['outcome']=='inconclusive' for e in history),
        'n_invalid': sum(e['outcome']=='invalid' for e in history),
        'cost_units': cost, 'successful_action_ids': ';'.join(sorted(proved)),
        'attempted_action_ids': ';'.join(e['action_id'] for e in history),
        'stop_reason': stop_reason,
        'compute_runtime_s': round(perf_counter() - start, 7),
        'blockers': ';'.join(verdict['blockers'][:5]),
    }
    return row, history



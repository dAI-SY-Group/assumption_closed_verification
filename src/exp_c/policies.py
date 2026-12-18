"""Two equal-information computational policies, neither representing humans.

- joint_portfolio: manuscript v7 prototype as shipped in Experiment A.
- impact_greedy: an engineering-inspired *competent* baseline. It uses the same
  evidence/type/scope/version guards and the same backend, and credits joint
  partial improvements to every deficient path; it differs by local iterative
  decision-making instead of global portfolio enumeration.
"""
from __future__ import annotations
from copy import deepcopy
from exp_a.planner import portfolios, admissible, portfolio_compatible


def globally_blocked(case: dict) -> bool:
    c = case['claim']
    return (not c['assumptions_verified'] or not c['interface_verified'] or
            not any(c['applicability'].get(a) == 'SAT' for a in c['scope_atoms']) or
            any(c['applicability'].get(a) == 'UNKNOWN' for a in c['scope_atoms']))


def usable_candidates(case):
    cl = case['claim']
    available = []
    for a in case['actions']:
        if a['status'] != 'available':
            continue
        if not any(cl['applicability'].get(atom) == 'SAT' and
                   admissible(a, cl, atom, proposed=True, refutations=case['refutations'])
                   for atom in cl['scope_atoms']):
            continue
        if any(cl['applicability'].get(atom) == 'SAT' and atom in a['scope_atoms'] and
                   not admissible(a, cl, atom, proposed=True, refutations=case['refutations'])
                   for atom in cl['scope_atoms']):
            continue
        available.append(a)
    return available


def action_bundle(case: dict, action_id: str) -> list[dict] | None:
    lookup = {a['id']: a for a in usable_candidates(case)}
    visited: set[str] = set()
    order: list[dict] = []
    stack: set[str] = set()

    def visit(aid: str) -> bool:
        if aid in stack: return False
        if aid in visited: return True
        if aid not in lookup: return False
        stack.add(aid)
        for prereq in lookup[aid].get('requires', []):
            if not visit(prereq): return False
        stack.remove(aid)
        visited.add(aid)
        order.append(lookup[aid])
        return True

    if not visit(action_id) or not portfolio_compatible(order): return None
    return order


def deficiency_score(case: dict, tentative=()) -> float:
    """Total partial contract deficit in assumed units; only ranks actions.

    A missing property attracts a fixed nonzero penalty. A partial improvement
    in *any* over-budget path counts, so two jointly necessary bounds can each
    contribute. This avoids using a deliberately crippled singleton baseline.
    """
    cl = case['claim']
    score = 0.
    for atom in cl['scope_atoms']:
        if cl['applicability'][atom] != 'SAT': continue
        items = [e for e in case['evidence'] if admissible(e, cl, atom)]
        items += [a for a in tentative if admissible(a, cl, atom, proposed=True,
                                                   refutations=case['refutations'])]
        for token in case['required_tokens']:
            if not any(e['kind'] == 'token' and e['token'] == token for e in items):
                score += cl['deadline_ms']
        for edge in case['required_delivery']:
            if not any(e['kind'] == 'delivery' and e['edge'] == edge for e in items):
                score += cl['deadline_ms']
        for path in case['paths']:
            bounds = []
            for edge in path:
                candidates = [e['bound_ms'] for e in items
                              if e['kind'] == 'bound' and e['edge'] == edge]
                if candidates:
                    bounds.append(min(candidates))
                else:
                    bounds.append(cl['deadline_ms'] * 2)
            score += max(0, sum(bounds) - cl['deadline_ms'])
    return score


def choose(case: dict, policy: str) -> tuple[str | None, dict]:
    if globally_blocked(case):
        return None, {'decision': 'blocked_by_unresolved_assumptions_or_applicability'}
    if policy == 'joint_portfolio':
        plan = portfolios(case)
        if not plan['portfolios']:
            return None, {'decision': 'no_feasible_candidate_portfolio',
                          'search_subsets': plan['evaluated_subsets']}
        for p in plan['portfolios']:
            ids = set(p['actions'])
            options = [a for a in case['actions'] if a['id'] in ids and
                       not set(a.get('requires', [])) & ids]
            if not options:
                continue
            best = min(options, key=lambda a: (a['estimated_cost'], a['id']))
            return best['id'], {'decision': 'joint_min_cost_portfolio', 'portfolio': p['actions'],
                                'portfolio_estimated_cost': p['estimated_cost'],
                                'search_subsets': plan['evaluated_subsets']}
        return None, {'decision': 'prerequisite_deadlock'}
    if policy != 'impact_greedy':
        raise ValueError(policy)
    # Strong, inexpensive feasibility screening available to a conventional
    # contract-impact workflow: optimistically take EVERY individually eligible
    # candidate. If even that relaxation fails, no proof attempt can close the
    # current deficit. This is deliberately stronger than a naive greedy strawman.
    candidates = usable_candidates(case)
    if deficiency_score(case, candidates) > 1e-10:
        return None, {'decision': 'optimistic_contract_infeasible',
                      'optimistic_residual': round(deficiency_score(case,candidates),4)}
    base = deficiency_score(case)
    options = []
    for a in usable_candidates(case):
        bundle = action_bundle(case, a['id'])
        if not bundle: continue
        gain = base - deficiency_score(case, bundle)
        if gain <= 1e-10: continue
        cost = sum(x['estimated_cost'] for x in bundle)
        # Candidate closure required before the selected action can be used.
        options.append((-(gain/cost), cost, a['id'], bundle, gain))
    if not options:
        return None, {'decision': 'no_positive_local_deficit_reduction', 'initial_deficit': base}
    _, _, _, bundle, gain = min(options, key=lambda x: x[:3])
    first = bundle[0]
    return first['id'], {'decision': 'impact_prioritized_local_gain',
                         'estimated_gain_units': round(gain, 4),
                         'initial_deficit': round(base, 4),
                         'required_bundle': [a['id'] for a in bundle]}

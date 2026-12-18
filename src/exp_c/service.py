"""Frozen *synthetic* proof service for Experiment C.

This service is a fixture and not an on-road safety oracle, solver timing
measurement, or a human engineer. Each algorithm receives the same proof
result for the same (case, action), independent of action order. Neither policy
may inspect hidden outcomes before requesting an attempt.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from dataclasses import dataclass, field

from exp_a.planner import admissible


def fraction(*parts: object) -> float:
    payload = json.dumps(parts, sort_keys=True, separators=(',', ':'))
    return int(sha256(payload.encode()).hexdigest()[:13], 16) / float(16**13)


def frozen_truth(case: dict, *, seed: int = 20261113) -> dict:
    """Construct rectangular finite outcomes consistent with initial accepted bounds.

    Truth is a *made-up hidden toy world*, not a property of the actual AEB.
    """
    truth = {}
    cl = case['claim']
    edges = sorted({e for path in case['paths'] for e in path})
    for atom in cl['scope_atoms']:
        truth[atom] = {}
        for edge in edges:
            known = [e['bound_ms'] for e in case['evidence']
                     if e['kind'] == 'bound' and e['edge'] == edge and admissible(e, cl, atom)]
            max_allowed = min(known) if known else max(1, cl['deadline_ms'])
            ratio = .55 + .45 * fraction('truth', seed, case['id'], atom, edge)
            observed = int(max_allowed * ratio)
            # Preserve *existing* validated witnesses: the scripted world must
            # not contradict a previously established model counterexample.
            prior = [r['observed_ms'] for r in case.get('refutations', [])
                     if r.get('validated') and r['edge'] == edge and atom in r['scope_atoms']
                     and r.get('scope_semantics') == cl['scope_semantics']
                     and all(cl['versions'].get(d) == v for d,v in r['dependencies'].items())]
            if prior:
                observed = max(observed, max(prior))
            if known and observed > max_allowed:
                raise ValueError('Fixture has inconsistent initial proof and counterexample')
            truth[atom][edge] = observed
    return truth


@dataclass
class HiddenService:
    case: dict
    seed: int = 20261113
    world: dict = field(init=False)

    def __post_init__(self):
        self.world = frozen_truth(self.case, seed=self.seed)

    def result_for(self, action: dict) -> dict:
        """Only call from an *attempt* or independent post-hoc audit.

        Methods are synthetic: deterministic status reflects a scripted
        combination of an exhaustive bounded-world check and artificial
        availability/validity failures. Costs are assigned effort units.
        """
        cid, aid = self.case['id'], action['id']
        cost_factor = .75 + .5 * fraction('effort', self.seed, cid, aid)
        cost = round(max(.01, action['estimated_cost'] * cost_factor), 3)
        result = {'action_id': aid, 'actual_cost_units': cost,
                  'oracle': 'scripted_finite_model_fixture',
                  'method': action['method']}
        if fraction('artifact-invalid', self.seed, cid, aid) < .025:
            return dict(result, outcome='invalid', reason='scripted_bad_artifact')
        if action['method'] == 'smt_model' and fraction('timeout', self.seed, cid, aid) < .15:
            return dict(result, outcome='inconclusive', reason='scripted_resource_limit')
        if action['method'] == 'exhaustive_model' and fraction('timeout', self.seed, cid, aid) < .015:
            return dict(result, outcome='inconclusive', reason='scripted_resource_limit')
        if action['kind'] == 'token':
            # Engineering review tokens are never deduced from timing traces.
            # An explicit SCRIPTED externally supplied assumption is used in
            # selected fixture cases; no claim of a real sign-off is made.
            if fraction('external-review', self.seed, cid, aid) < .72:
                outcome = 'proved'
                reason = 'synthetic_external_review_stub'
            else:
                return dict(result, outcome='inconclusive', reason='external_review_not_available')
        elif action['kind'] == 'delivery':
            existing = any(e['kind'] == 'delivery' and e['edge'] == action['edge'] and
                           any(admissible(e, self.case['claim'], at) for at in self.case['claim']['scope_atoms'])
                           for e in self.case['evidence'])
            delivery_ok = existing or fraction('delivery', self.seed, cid, action['edge']) < .88
            if not delivery_ok:
                atom = next((a for a in action['scope_atoms'] if a in self.world), action['scope_atoms'][0])
                return dict(result, outcome='refuted', reason='scripted_missing_delivery',
                            witness={'edge': action['edge'], 'atom': atom, 'event_delivered': False})
            outcome, reason = 'proved', 'finite_model_event_delivery_fixture'
        else:
            for atom in action['scope_atoms']:
                if self.case['claim']['applicability'].get(atom) != 'SAT' or atom not in self.world:
                    return dict(result, outcome='inconclusive', reason='scope_not_modeled')
                observed = self.world[atom][action['edge']]
                if observed > action['bound_ms']:
                    return dict(result, outcome='refuted', reason='finite_model_counterexample',
                                witness={'edge': action['edge'], 'atom': atom,
                                         'observed_ms': observed})
            outcome, reason = 'proved', 'finite_model_exhaustive_fixture'
        artifact = sha256(json.dumps([self.seed, cid, action, self.world],
                                     sort_keys=True).encode()).hexdigest()
        return dict(result, outcome=outcome, reason=reason, artifact_sha256=artifact)


def current_case(case: dict, attempted: set[str], proved: set[str],
                 accepted_records: list[dict], refutations: list[dict]) -> dict:
    """Project public post-attempt state without exposing future outcomes."""
    c = deepcopy(case)
    c['evidence'].extend(deepcopy(accepted_records))
    c['refutations'].extend(deepcopy(refutations))
    for a in c['actions']:
        if a['id'] in attempted or any(i in proved for i in a.get('excludes', [])):
            a['status'] = 'exhausted'
        if a['status'] == 'available':
            if any(a['id'] in b.get('excludes', []) for b in c['actions'] if b['id'] in proved):
                a['status'] = 'exhausted'
            if any(r in attempted and r not in proved for r in a.get('requires', [])):
                a['status'] = 'exhausted'
        a['requires'] = [req for req in a.get('requires', []) if req not in proved]
    return c


def accepted_from(action: dict, outcome: dict) -> dict:
    if outcome['outcome'] != 'proved':
        raise ValueError('No proof record can be acquired without a successful proof result')
    rec = deepcopy(action)
    rec.update(id='verified:' + action['id'], status='proved', integrity=True,
               artifact_sha256=outcome['artifact_sha256'])
    rec.pop('estimated_cost', None)
    rec.pop('requires', None)
    rec.pop('excludes', None)
    rec['acquisition_provenance'] = 'synthetic_external_review_stub' if action['kind'] == 'token' else 'scripted_finite_model_fixture'
    return rec


def refutation_from(action: dict, result: dict) -> list[dict]:
    if result['outcome'] != 'refuted' or action['kind'] != 'bound':
        return []
    witness = result['witness']
    return [{'edge': action['edge'], 'observed_ms': witness['observed_ms'],
             'scope_atoms': [witness['atom']], 'scope_semantics': action['scope_semantics'],
             'dependencies': deepcopy(action['dependencies']), 'validated': True}]

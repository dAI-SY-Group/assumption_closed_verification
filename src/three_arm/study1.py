"""Paired, three-arm restricted finite-contract change experiments.

The original lifecycle code is imported without edits. The unchecked arm is a
counterfactual *diagnostic* and never reaches the trusted assurance gate.
The cost model deliberately separates assigned synthetic verification units
from measured local CPU/wall time; its per-check accounting is predeclared.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from collections import Counter
import csv
import json
import platform
import sys

from lifecycle.chain import (
    Engine, REQUIRED, TASK_BY_ID, qualification, independent_reference,
    validated_record, admissible, portfolio,
)

# The eight independent mandatory tasks of the ORIGINAL reviewed restricted
# source-claim branch. These are not a substitute for an unreviewed new atom.
MANDATORY_TASKS = (
    'supervisor_mode', 'supervisor_stop_command', 'vehicle_tracking',
    'finite_identity_model_link', 'formula_pullback',
    'causal_command_interface', 'nonvacuous_urgent_scope',
    'contract_only_composition',
)
# Transparent *assigned* cost of one artifact verification or gate scan;
# synthetic convenience choice, not a conversion from wall time.
CHECK_UNIT_COST = F('1/10')
SUPPORTED = 'supported_restricted_source_model'

@dataclass(frozen=True)
class Episode:
    id: str
    change: dict
    expectation: str
    rationale: str
    prior_expansion: bool = False

EPISODES = (
    Episode('vehicle_V2_original_0p5', {'vehicle': 'V2'}, 'model_refuted',
            'source-derived one-step V2 tracking error 0.7 refutes old 0.5 claim'),
    Episode('vehicle_V2_revised_0p7', {'vehicle': 'V2', 'bound': '7/10'}, SUPPORTED,
            'reviewed weaker target matched to V2 tracking bound; closure reused'),
    Episode('scope_expansion_unreviewed', {'scope': 'urgent_0_10_plus_other'}, 'open',
            'new atom has no validated source interpretation, so full proof service unavailable'),
    Episode('scope_restriction_to_covered', {'scope': 'urgent_0_10'}, SUPPORTED,
            'prior expanded-scope claim was open; restriction restores original evidence view', True),
)


def baseline_engine():
    e = Engine()
    for t in MANDATORY_TASKS:
        a = e.attempt(t)
        assert validated_record(a), (t, a['result'])
    assert e.inspect('original_complete')['status'] == SUPPORTED
    assert len(e.historical) == 8
    return e


def _scoped_setup(ep):
    e = baseline_engine()
    if ep.prior_expansion:
        e.change(scope='urgent_0_10_plus_other')
        assert e.inspect('before_restriction')['status'] == 'open'
    e.change(**ep.change)
    return e


def _unsafe_diagnostic(historical, current_ctx, bound):
    """Never uses qualification/admissible. Only describes an UNSAFE mistake.

    This is not a trusted status and cannot be exported as a claim assertion.
    """
    blindly_assumed = set()
    for rec in historical:
        if rec.get('result', {}).get('status') == 'proof':
            task = TASK_BY_ID.get(rec.get('task_id'))
            if task:
                blindly_assumed.update(task.facts)
    return {
        'hypothetical_unsupported_promotion': REQUIRED <= blindly_assumed,
        'claimed_facts_without_current_checks': sorted(blindly_assumed),
        'ignored_current_version': current_ctx['vehicle'],
        'ignored_current_scope': current_ctx['scope'],
        'ignored_current_target': str(bound),
        'trusted_assurance_decision': None,
    }


def run_arm(ep, arm):
    assert arm in ('full_reexecution', 'checked_selective', 'unchecked_diagnostic')
    engine = _scoped_setup(ep)
    original_proofs = tuple(engine.historical)
    original_count = len(original_proofs)
    bound = engine.bound
    ctx = engine.ctx.copy()
    gate_records = []
    dispatched = []
    plan_result = None
    plan_wall_ns = 0
    verification_service_wall_ns = 0
    gate_check_wall_ns = 0
    start_wall, start_cpu = perf_counter_ns(), process_time_ns()

    if arm == 'unchecked_diagnostic':
        diag = _unsafe_diagnostic(original_proofs, ctx, bound)
        result = {
            'status': 'NOT_TRUSTED_DIAGNOSTIC', 'blockers': [],
            'accepted_tasks': [],
        }
        reference = independent_reference(original_proofs, ctx, bound)
        assert reference[0] == (SUPPORTED if ep.id == 'scope_restriction_to_covered' else 'open')
        admissible_original_count = 0  # unchecked arm does not examine records
        checker_ops = 0
        trusted_supported_set = []
        baseline_unchecked_promotion = bool(diag['hypothetical_unsupported_promotion'])
    else:
        # Unreviewed atom cannot be dispatched to the restricted source-model
        # proof service. A conservative comparator must record this blocker,
        # not fabricate successful proofs covering unknown extra behavior.
        scope_unhandled = ctx['scope'] != 'urgent_0_10'
        if arm == 'full_reexecution':
            tasks = () if scope_unhandled else MANDATORY_TASKS
        else:
            p0 = perf_counter_ns()
            plan_result = portfolio(engine.historical, ctx, bound)
            plan_wall_ns = perf_counter_ns() - p0
            tasks = tuple(plan_result['portfolio']) if plan_result['feasible'] else ()
            if not scope_unhandled:
                predicted = set(qualification(engine.historical, ctx, bound)['blockers'])
                assert not tasks or predicted.issuperset(set().union(*(TASK_BY_ID[x].facts for x in tasks)))
        for tid in tasks:
            attempt_start=perf_counter_ns()
            new = engine.attempt(tid)
            verification_service_wall_ns += perf_counter_ns()-attempt_start
            dispatched.append(new)
        if arm == 'full_reexecution':
            gate_records = [z for z in dispatched if validated_record(z)]
        else:
            gate_records = list(engine.historical)
        checker_start=perf_counter_ns()
        result = qualification(gate_records, ctx, bound, engine.countermodels)
        reference = independent_reference(gate_records, ctx, bound, engine.countermodels)
        gate_check_wall_ns += perf_counter_ns()-checker_start
        assert (result['status'], result['blockers']) == reference, (ep.id, arm, result, reference)
        assert result['status'] == ep.expectation, (ep.id, arm, result)
        checker_start=perf_counter_ns()
        admissible_original_count = sum(admissible(z, ctx) for z in original_proofs) if arm == 'checked_selective' else 0
        gate_check_wall_ns += perf_counter_ns()-checker_start
        # Each dispatched result undergoes a checker pass; the final gate
        # scans all candidate proof records. Contradictions are diagnosed
        # through a separate explicit countermodel, not counted as proofs.
        checker_ops = len(dispatched) + len(gate_records)
        trusted_supported_set = [f"{ep.id}:{ctx['vehicle']}:{ctx['scope']}:{bound}"] if result['status'] == SUPPORTED else []
        baseline_unchecked_promotion = False
        diag = None

    wall_ns = perf_counter_ns() - start_wall
    cpu_ns = process_time_ns() - start_cpu
    proof_cost = sum((TASK_BY_ID[z['task_id']].cost for z in dispatched), F(0))
    checker_cost = CHECK_UNIT_COST * checker_ops
    total_cost = proof_cost + checker_cost
    # Diagnostic under full fresh accepted target; stale-only insufficiency
    # is intentionally different from actual claim falsehood.
    return {
        'episode': ep.id, 'arm': arm, 'changed_claim_context': ctx,
        'target_bound': str(bound), 'expected_final_status': ep.expectation,
        'trusted_final_status': result['status'], 'trusted_claim_set': trusted_supported_set,
        'trusted_blockers': result.get('blockers', []),
        'counterexample_present': bool(engine.countermodels),
        'executed_tasks': [a['task_id'] for a in dispatched],
        'original_v1_proof_artifact_sha256': [r['sha256'] for r in original_proofs],
        'new_attempt_records': dispatched,
        'executed_task_count': len(dispatched),
        'verification_outcomes': dict(Counter(a['result']['status'] for a in dispatched)),
        'kept_prior_proofs': admissible_original_count,
        'prior_checked_ledger_records': original_count,
        'gate_candidate_proofs': len(gate_records),
        'check_operations_assigned': checker_ops,
        'assigned_proof_cost_units': str(proof_cost),
        'assigned_checking_overhead_units': str(checker_cost),
        'assigned_total_cost_units': str(total_cost),
        'local_wall_s_new_run': wall_ns / 1e9,
        'local_cpu_s_new_run': cpu_ns / 1e9,
        'plan_wall_s_new_run': plan_wall_ns / 1e9,
        'local_proof_service_wall_s_new_run': verification_service_wall_ns / 1e9,
        'local_gate_and_reference_wall_s_new_run': gate_check_wall_ns / 1e9,
        'plan_hypothetical': plan_result,
        'reference_status_for_historical_only': reference[0] if arm == 'unchecked_diagnostic' else None,
        'untrusted_diagnostic': diag,
        'diagnostic_unsupported_promotion': baseline_unchecked_promotion,
        'independent_reference_matches': arm != 'unchecked_diagnostic',
    }


def run_all(out: Path):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    records = [run_arm(e, a) for e in EPISODES for a in
               ('full_reexecution', 'checked_selective', 'unchecked_diagnostic')]
    stats = []
    for ep in EPISODES:
        x = {r['arm']: r for r in records if r['episode'] == ep.id}
        full, selective, unsafe = (x[a] for a in ('full_reexecution', 'checked_selective', 'unchecked_diagnostic'))
        assert full['trusted_final_status'] == selective['trusted_final_status'] == ep.expectation
        assert full['trusted_claim_set'] == selective['trusted_claim_set']
        costs = {k:F(v['assigned_total_cost_units']) for k,v in x.items()}
        assert unsafe['trusted_final_status'] == 'NOT_TRUSTED_DIAGNOSTIC'
        stats.append({
            'episode':ep.id,'target_verdict':ep.expectation,
            'full_executed_tasks':full['executed_task_count'],
            'selective_executed_tasks':selective['executed_task_count'],
            'full_total_units':str(costs['full_reexecution']),
            'selective_total_units':str(costs['checked_selective']),
            'full_minus_selective_units':str(costs['full_reexecution']-costs['checked_selective']),
            'same_trusted_claim_set':True,
            'unchecked_hypothetical_promotion':unsafe['diagnostic_unsupported_promotion'],
            'unchecked_promotion_unjustified':unsafe['diagnostic_unsupported_promotion'] and ep.expectation!=SUPPORTED,
            'relative_scope':ep.change.get('scope', 'unchanged'),
        })
    (out/'study1_arms.json').write_text(json.dumps(records,indent=2,sort_keys=True)+'\n')
    (out/'study1_episodes.json').write_text(json.dumps(stats,indent=2,sort_keys=True)+'\n')
    with (out/'study1_full_new_attempt_ledger.jsonl').open('w') as f:
        for row in records:
            for attempt in row['new_attempt_records']:
                f.write(json.dumps({'episode':row['episode'],'arm':row['arm'],
                                    'proof_record':attempt},sort_keys=True)+'\n')
    with (out/'study1_paired_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(stats[0]));w.writeheader();w.writerows(stats)
    with (out/'study1_arm_table.csv').open('w',newline='') as f:
        cols=['episode','arm','trusted_final_status','executed_task_count','assigned_proof_cost_units',
              'assigned_checking_overhead_units','assigned_total_cost_units','kept_prior_proofs',
              'local_wall_s_new_run','local_cpu_s_new_run',
              'local_proof_service_wall_s_new_run','local_gate_and_reference_wall_s_new_run',
              'diagnostic_unsupported_promotion']
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
        for x in records:w.writerow({c:x.get(c) for c in cols})
    metadata={'study':'three_arm_selective_reuse','run_kind':'NEW_RUN',
              'python':sys.version,'platform':platform.platform(),
              'episodes':len(EPISODES),'paired_arm_rows':len(records),
              'episodes_summary':stats}
    (out/'study1_summary.json').write_text(json.dumps(metadata,indent=2,sort_keys=True)+'\n')
    return metadata


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--out',required=True)
    args=p.parse_args()
    x=run_all(Path(args.out))
    for y in x['episodes_summary']:
        print(y)

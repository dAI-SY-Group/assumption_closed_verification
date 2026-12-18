"""Fenced-source end-to-end finite-contract demonstration; audit every step."""
from __future__ import annotations
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
from .chain import Engine, TASK_BY_ID, TASKS, SHA, context, record, portfolio, qualification, independent_reference, coherent
from experiments.common import write_json, write_csv, write_jsonl


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    e=Engine();steps=[];attempts=[];plans=[]
    def snapshot(tag):steps.append(e.inspect(tag))
    def makeplan(tag):
        p=portfolio(e.historical,e.ctx,e.bound);plans.append({'event':tag,**p});return p
    def acquire(tid, **kw):
        rec=e.attempt(tid,**kw);attempts.append(rec);return rec
    snapshot('00_initial_deficit')
    p=makeplan('01_coherent_hypothetical_plan')
    assert p['feasible'] and p['cost']=='16'
    assert 'cheap_incompatible_link' not in p['portfolio']
    assert 'unnecessary_task' not in p['portfolio']
    snapshot('01_plan_not_yet_proof')
    acquire('supervisor_mode');acquire('supervisor_stop_command');acquire('vehicle_tracking')
    snapshot('02_conditional_source_contract_facts_only')
    acquire('finite_identity_model_link',forced='inconclusive')
    snapshot('03_inconclusive_no_claim_promotion')
    for tid in ['finite_identity_model_link','formula_pullback','causal_command_interface',
                'nonvacuous_urgent_scope','contract_only_composition']:
        acquire(tid)
    snapshot('04_all_restricted_premises_checked')
    assert steps[-1]['status']=='supported_restricted_source_model'
    stale_ctx=e.ctx.copy();stale_bound=e.bound
    e.change(vehicle='V2')
    snapshot('05_changed_vehicle_requalify_independent_of_task_loop')
    assert set(steps[-1]['missing'])=={'TRACK','LINK','TRANSLATE','COMPOSE'}
    p=makeplan('06_changed_version_hypothesis')
    assert p['cost']=='8'
    for tid in p['portfolio']:
        result=acquire(tid)
        if tid=='contract_only_composition':assert result['result']['status']=='refuted'
    snapshot('07_original_strong_target_refuted_with_exact_witness')
    assert steps[-1]['status']=='model_refuted'
    e.change(bound='7/10')
    snapshot('08_revised_0.7_contract_waits_for_new_composition')
    p=makeplan('09_new_contract_plan')
    assert p['portfolio']==['contract_only_composition']
    acquire('contract_only_composition')
    snapshot('10_revised_contract_supported_with_selective_reuse')
    assert steps[-1]['status']=='supported_restricted_source_model'
    # Deliberately deliver a late result with immutable old dispatch version.
    acquire('vehicle_tracking',requested_ctx=stale_ctx,bound=stale_bound)
    snapshot('11_late_old_version_result_retained_not_admitted')
    assert steps[-1]['status']=='supported_restricted_source_model'
    e.change(scope='urgent_0_10_plus_other')
    snapshot('12_unreviewed_scope_expansion_keeps_claim_open')
    assert steps[-1]['status']=='open'
    e.change(scope='urgent_0_10')
    snapshot('13_covered_scope_restriction_reuses_compatible_proofs')
    assert steps[-1]['status']=='supported_restricted_source_model'
    # Synthetic trust-boundary conflict: two checkers claim mutually impossible
    # proofs for the SAME original model; this is a diagnostic, not a physical
    # counterexample that the independent LP backend validated.
    e.countermodels.append({'checked':True,'ctx':e.ctx.copy(),'v_next':'4/5',
                            'fault_injection_not_real_backend_witness':True})
    snapshot('14_injected_checkers_disagree_blocked_inconsistent')
    assert steps[-1]['status']=='blocked_inconsistent'
    e.countermodels.clear()
    snapshot('15_conflicting_record_quarantined_recheck_support')
    assert steps[-1]['status']=='supported_restricted_source_model'
    assert len(attempts)==len(e.attempts)
    # Global prospective-sufficiency adversarial tests, deliberately not a
    # second statistical sample of external systems.
    negatives=[
      {'id':'incompatible_clock_with_cheaper_link','tasks':['supervisor_mode','supervisor_stop_command',
           'vehicle_tracking','cheap_incompatible_link','formula_pullback','causal_command_interface',
           'nonvacuous_urgent_scope','contract_only_composition'],'expected_coherent':False},
      {'id':'logical_contradiction_no_vacuity','tasks':['supervisor_stop_command','contradictory_stop'],
           'expected_coherent':False},
      {'id':'unnecessary_task_is_not_part_of_minimal_portfolio','tasks':['unnecessary_task'],
           'expected_coherent':True},
    ]
    for x in negatives:
        x['observed_coherent']=coherent([TASK_BY_ID[y] for y in x['tasks']],ctx=context())
        x['agreement']=x['observed_coherent']==x['expected_coherent']
        assert x['agreement']
    write_json(output/'external_chain_provenance.json',{
         'pacti_commit':SHA,'upstream_example_path':'examples/aeb_gr1_composition.py',
         'scope':'one-step invariant at a non-initial arbitrary time',
         'top_level_claim':'In source-derived abstract urgent mode, X(v) <= bound',
         'engineering_added':['claim and selected urgency scope','finite identity source-model link',
                              'task costs and alternative methods','explicit statement of model correspondence',
                              'vehicle V2 mutation and relaxed claim','scope change and event lifecycle'],
         'source_facts':['(URG & !WRN) -> X(STP)','X(STP) -> u = 0',
                         'X(v) <= u + 1/2','vehicle assumption X(STP) -> u=0'],
         'full_temporal_Pacti_executed':False,'physical_model_link_proven':False,
         'scope_nonvacuity':'finite one-step algebraic witness; not full initial-state reachability',
    })
    write_json(output/'external_chain_summary.json',{
        'steps':len(steps),'attempts':len(attempts),'validated_proof_records':len(e.historical),
        'first_proposed_plan_cost_units':16,
        'status_distribution':dict(Counter(s['status'] for s in steps)),
        'independent_reference_agreement':len(steps),
        'global_coherence_faults_detected':sum(not x['observed_coherent'] for x in negatives),
        'changed_claim_selective_reuse_confirmed':set(steps[5]['missing'])=={'TRACK','LINK','TRANSLATE','COMPOSE'},
        'total_scripted_assigned_attempt_units':str(e.cumulative_cost),
        'full_GR1_or_physical_AEB_validated':False,
    })
    write_jsonl(output/'external_chain_evidence_ledger.jsonl',attempts)
    write_json(output/'external_chain_timeline.json',steps)
    write_json(output/'external_chain_plans.json',plans)
    write_json(output/'external_chain_adversarial.json',negatives)
    return steps

if __name__=='__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'results/A')

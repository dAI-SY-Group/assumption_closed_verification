"""Targeted lifecycle checks: source provenance, prospective plan and evidence gate."""
from copy import deepcopy
from fractions import Fraction as F
import csv,json
from pathlib import Path
import pytest
from lifecycle.chain import (SHA,CLAUSES,Engine,TASKS,TASK_BY_ID,context,record,
                          coherent,portfolio,qualification,independent_reference,
                          validated_record,current_facts,REQUIRED,proof_service)
from lifecycle.chain_run import run as run_chain
from lifecycle.b_audit import run as run_b
from lifecycle.c_analysis import aggregate_matched,hard_matched,per_case_cost


def test_pinned_source_provenance():
    assert len(SHA)==40
    assert CLAUSES['MODE']['line']==277
    assert CLAUSES['STOP']['line']==293
    assert CLAUSES['TRACK']['line']==345


def test_plan_covers_all_mandatory_not_arbitrary_single_task():
    p=portfolio([],context(),F('1/2'))
    assert p['feasible'] and F(p['cost'])==16
    assert 'cheap_incompatible_link' not in p['portfolio']
    assert 'unnecessary_task' not in p['portfolio']
    assert 'direct_supervisor_lemma' not in p['portfolio']
    assert set().union(*(set(TASK_BY_ID[i].facts) for i in p['portfolio']))>=REQUIRED


def test_no_premature_support():
    e=Engine()
    assert e.inspect('start')['status']=='open'
    e.attempt('vehicle_tracking')
    assert e.inspect('one_conditional_lemma')['status']=='open'
    assert 'MODE' in e.inspect('still_missing')['missing']


def test_all_true_conjunction_required():
    e=Engine()
    for tid in portfolio([],e.ctx,e.bound)['portfolio'][:-1]:e.attempt(tid)
    assert e.inspect('no_composition')['status']=='open'
    e.attempt('contract_only_composition')
    assert e.inspect('after_composition')['status']=='supported_restricted_source_model'


def test_inconclusive_does_not_admit():
    a=record(TASK_BY_ID['vehicle_tracking'],context(),forced='inconclusive')
    assert not validated_record(a)
    assert 'TRACK' in qualification([a],context(),F('1/2'))['blockers']


def test_changed_version_selective_preservation():
    e=Engine()
    for tid in portfolio([],e.ctx,e.bound)['portfolio']:e.attempt(tid)
    assert e.inspect('v1')['status']=='supported_restricted_source_model'
    e.change(vehicle='V2')
    assert set(e.inspect('v2')['missing'])=={'TRACK','LINK','TRANSLATE','COMPOSE'}
    assert {'MODE','STOP','INTERFACE','NONVAC'}<=current_facts(e.historical,e.ctx,e.bound)[0]


def test_real_rational_model_mutation_counterexample():
    r=proof_service(TASK_BY_ID['contract_only_composition'],context('V2'),F('1/2'))
    assert r['status']=='refuted' and r['witness']['v_next']=='7/10'
    assert proof_service(TASK_BY_ID['contract_only_composition'],context('V2'),F('7/10'))['status']=='proof'


def test_mutations_do_not_create_fake_scope_support():
    e=Engine()
    e.change(scope='urgent_0_10_plus_other')
    assert e.inspect('new_scope')['status']=='open'
    assert not portfolio([],e.ctx,e.bound)['feasible']


def test_incompatible_hypotheses_are_rejected():
    x=[TASK_BY_ID['supervisor_stop_command'],TASK_BY_ID['contradictory_stop']]
    assert not coherent(x,ctx=context())
    y=[TASK_BY_ID['supervisor_mode'],TASK_BY_ID['cheap_incompatible_link']]
    assert not coherent(y,ctx=context())


def test_invalid_hash_does_not_poison_independent_valid_proof():
    e=Engine()
    for tid in portfolio([],e.ctx,e.bound)['portfolio']:e.attempt(tid)
    a=deepcopy(e.historical[0]);a['result']['facts']=['FRAUD']
    assert not validated_record(a)
    assert qualification(e.historical+[a],e.ctx,e.bound)['status']=='supported_restricted_source_model'


def test_independent_gate_agrees_on_subsets():
    baseline=[record(TASK_BY_ID[t],context()) for t in portfolio([],context(),F('1/2'))['portfolio']]
    for mask in range(256):
        subset=[baseline[i] for i in range(8) if mask&(1<<i)]
        x=qualification(subset,context(),F('1/2'))
        y=independent_reference(subset,context(),F('1/2'))
        assert (x['status'],x['blockers'])==y


def test_full_chain_completes_and_logs(tmp_path):
    steps=run_chain(tmp_path)
    assert len(steps)==14
    assert steps[4]['status']=='supported_restricted_source_model'
    assert steps[5]['status']=='open'
    assert steps[6]['status']=='model_refuted'
    assert steps[8]['status']=='supported_restricted_source_model'
    assert steps[12]['status']=='blocked_inconsistent'
    summary=json.loads((tmp_path/'external_chain_summary.json').read_text())
    assert summary['independent_reference_agreement']==14


def test_b_details(tmp_path):
    steps=run_b(tmp_path)
    assert len(steps)==8
    assert steps[1]['suite_verdict']=='open'
    with (tmp_path/'b_mutation_line_items.csv').open() as f:assert len(list(csv.DictReader(f)))==19


def test_c_aggregate_count_and_reference_without_new_time_runs():
    data=[{'matched_budget_s':s,'policy':p,'solution_found':True,'censored':False,
           'strict_wall_budget_overrun':False,'ref_status':'optimal','gap_to_optimum':0.0}
           for s in (0.01,0.05,0.1) for p in ('impact','exact','screened','anytime') for _ in range(10)]
    assert len(aggregate_matched(data))==12


def test_no_true_claim_from_unverified_bool():
    e=Engine();p=portfolio([],e.ctx,e.bound)
    assert p['feasible']
    assert e.inspect('only_plan')['status']=='open'

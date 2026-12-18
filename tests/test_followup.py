"""Independent smoke, artifact-hygiene and false-promotion regressions."""
from fractions import Fraction as F
from pathlib import Path
import copy
import json
import tempfile

import pytest
from lifecycle.chain import Engine, TASK_BY_ID, qualification, context
from three_arm import study1
from native_audit import reproduction as study2


def test_frozen_original_eight_accepted():
    e=study1.baseline_engine()
    assert len(e.historical)==8
    assert e.inspect('test')['status']==study1.SUPPORTED


@pytest.mark.parametrize('ep',study1.EPISODES,ids=lambda x:x.id)
def test_full_vs_checked_selective_same_claim_and_blockers(ep):
    a=study1.run_arm(ep,'full_reexecution')
    b=study1.run_arm(ep,'checked_selective')
    assert a['independent_reference_matches']
    assert b['independent_reference_matches']
    assert a['trusted_final_status']==b['trusted_final_status']==ep.expectation
    assert a['trusted_claim_set']==b['trusted_claim_set']
    assert a['trusted_blockers']==b['trusted_blockers']


def test_vehicle_update_disallows_stale_four_facts():
    e=study1.baseline_engine()
    e.change(vehicle='V2')
    assert set(e.inspect('changed')['missing'])=={'TRACK','LINK','TRANSLATE','COMPOSE'}


def test_selective_planner_rechecks_all_four_vehicle_dependent_types():
    r=study1.run_arm(study1.EPISODES[1],'checked_selective')
    assert set(r['executed_tasks'])=={
        'vehicle_tracking','finite_identity_model_link','formula_pullback','contract_only_composition'}
    assert r['kept_prior_proofs']==4
    assert r['assigned_proof_cost_units']=='8'


def test_revised_target_requires_new_composition_not_old_record():
    e=study1.baseline_engine()
    e.change(vehicle='V2',bound='7/10')
    assert qualification(e.historical,e.ctx,e.bound)['status']=='open'
    assert 'COMPOSE' in qualification(e.historical,e.ctx,e.bound)['blockers']


def test_full_reexecution_omits_all_historical_evidence_in_gate():
    full=study1.run_arm(study1.EPISODES[1],'full_reexecution')
    assert full['kept_prior_proofs']==0
    assert full['gate_candidate_proofs']==8
    assert full['executed_task_count']==8


def test_do_not_forge_premises_for_expanded_atom():
    full=study1.run_arm(study1.EPISODES[2],'full_reexecution')
    checked=study1.run_arm(study1.EPISODES[2],'checked_selective')
    assert full['executed_task_count']==checked['executed_task_count']==0
    assert full['trusted_final_status']==checked['trusted_final_status']=='open'
    assert full['trusted_blockers']==['scope:unsupported_new_atom']


def test_unchecked_never_reaches_gate_or_exports_claim():
    for ep in study1.EPISODES:
        x=study1.run_arm(ep,'unchecked_diagnostic')
        assert x['trusted_final_status']=='NOT_TRUSTED_DIAGNOSTIC'
        assert x['trusted_claim_set']==[]
        assert x['untrusted_diagnostic']['trusted_assurance_decision'] is None


def test_unsafe_promotion_is_not_claim_truth():
    for ep in study1.EPISODES:
        x=study1.run_arm(ep,'unchecked_diagnostic')
        assert x['diagnostic_unsupported_promotion']
    x=study1.run_arm(study1.EPISODES[0],'full_reexecution')
    assert x['trusted_final_status']=='model_refuted'
    assert x['counterexample_present']


def test_diagnostic_scope_restriction_not_incorrect_promotion():
    ep=study1.EPISODES[3]
    full=study1.run_arm(ep,'full_reexecution')
    assert full['trusted_final_status']==study1.SUPPORTED
    assert study1.run_arm(ep,'unchecked_diagnostic')['diagnostic_unsupported_promotion']


def test_cost_overhead_explicit_and_included():
    ep=study1.EPISODES[1]
    full=study1.run_arm(ep,'full_reexecution')
    checked=study1.run_arm(ep,'checked_selective')
    for x in (full,checked):
        assert F(x['assigned_total_cost_units'])==(
            F(x['assigned_proof_cost_units'])+F(x['assigned_checking_overhead_units']))
        assert F(x['assigned_checking_overhead_units'])==F('1/10')*x['check_operations_assigned']
    assert F(full['assigned_total_cost_units']) - F(checked['assigned_total_cost_units']) == 8


def test_scope_expansion_may_have_negative_cost_saving():
    a=study1.run_arm(study1.EPISODES[2],'full_reexecution')
    b=study1.run_arm(study1.EPISODES[2],'checked_selective')
    assert F(a['assigned_total_cost_units'])<F(b['assigned_total_cost_units'])


def test_rerun_contains_all_twelve_rows_and_no_human_claim():
    with tempfile.TemporaryDirectory() as td:
        x=study1.run_all(Path(td))
        assert x['paired_arm_rows']==12 and x['episodes']==4
        assert sum(z['unchecked_promotion_unjustified'] for z in x['episodes_summary'])==2
        assert all(z['same_trusted_claim_set'] for z in x['episodes_summary'])


def test_native_dependency_pins():
    req=Path(study2.__file__).resolve().parents[2]/'requirements-pacti-pinned.txt'
    txt=req.read_text()
    assert 'pacti==0.4.0' in txt
    assert 'z3-solver==4.16.0.0' in txt


def test_pacti_commit_full_length_and_source_pin():
    assert len(study2.COMMIT)==40
    assert study2.COMMIT in study2.SOURCE_WEB
    assert 'aeb_gr1_composition.py' in study2.SOURCE_REL


def test_source_requires_genuine_pinned_git_repo():
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)
        (path/'examples').mkdir()
        (path/'examples/aeb_gr1_composition.py').write_text('pass\n')
        assert not study2.source_verified(path)['verified']


def test_native_without_external_data_fails_closed():
    with tempfile.TemporaryDirectory() as td:
        d=study2.run_all(Path(td)/'results',offline=True)
        assert not d['full_source_native_execution_success']
        assert not d['full_GR1_contract_proof_admitted']
        assert d['stages']['05_urgent_d5_reachability']['native_witness_exists'] is None
        assert d['stages']['06_system_trace_correspondence']['status']=='OPEN_unverified'
        assert d['stages']['03_native_evidence_adapter']['admitted_native_temporal_proofs']==0


def test_checksum_modification_fails_source_validation():
    e=study1.baseline_engine()
    edited=copy.deepcopy(e.historical[0])
    edited['result']['facts']=['fabricated_claim']
    from lifecycle.chain import validated_record
    assert not validated_record(edited)


def test_no_history_regression_in_primary_study_data():
    e=study1.baseline_engine()
    old_hashes=[a['sha256'] for a in e.historical]
    e.change(vehicle='V2',bound='7/10')
    assert [a['sha256'] for a in e.historical] == old_hashes
    assert qualification(e.historical,e.ctx,e.bound)['status']=='open'

from __future__ import annotations
import os
import tempfile
from pathlib import Path
import pytest
from native_audit.audit import (
    BUNDLE_SHA256,COMMIT,SOURCE,SOURCE_SHA256,PRINCIPAL,QUERIES,
    check_independent_reachability_and_implications,
    check_source,check_supplied_native_output,check_supplied_reachability_result,
    clauses_from_ast,create_typed_adapter_report,digest,execute,git_head,
    native_metadata_lifecycle,verify_native_source_output_match,
)
REPO=Path(os.environ['PACTI_REPO'])
SUPPORT=Path(os.environ['PACTI_SUPPORT_DIR'])

@pytest.fixture(scope='module')
def source_data():return check_source(REPO)
@pytest.fixture(scope='module')
def native_data():return check_supplied_native_output(SUPPORT/'stage1_full_output.txt')
@pytest.fixture(scope='module')
def solver_data():return check_independent_reachability_and_implications()

def test_original_commit(source_data):assert source_data['git_commit_verified']==COMMIT

def test_original_source_sha(source_data):assert source_data['example_sha256_verified']==SOURCE_SHA256

def test_ast_mode_guard_is_conditional(source_data):
    assert any(z['formula']=='(URG & !WRN) -> X(STP)' for z in source_data['transcribed_clauses'])

def test_ast_stop_is_conditional(source_data):
    assert any(z['formula']=='X(STP) -> u = 0' for z in source_data['transcribed_clauses'])

def test_ast_tracking_matches_exact_fraction(source_data):
    assert any(z['formula']=='X(v) <= u + 1/2' for z in source_data['transcribed_clauses'])

def test_ast_reject_missing_clauses():
    with pytest.raises(SyntaxError):clauses_from_ast('def bogus:')

def test_supplied_native_principal_checks(native_data):
    assert native_data['checked_true_count']==len(PRINCIPAL)==13

def test_native_stdout_unproved_refinement_is_not_admitted(native_data):
    assert native_data['additional_native_refinement_not_proved']=='Q <= C_S'

def test_native_stdout_has_both_operators(native_data):
    assert native_data['contains_composition_output'] and native_data['contains_quotient_output']

def test_native_stdout_hash_detects_tampering(native_data):
    s=(SUPPORT/'stage1_full_output.txt').read_text().replace('initial assumption: True','initial assumption: False')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'altered.txt';p.write_text(s)
        with pytest.raises(AssertionError):check_supplied_native_output(p)

def test_native_output_comparison_matches_itself(native_data):
    x=verify_native_source_output_match(SUPPORT/'stage1_full_output.txt',SUPPORT/'stage1_full_output.txt')
    assert x['local_native_run_matches_supplied_principal_checks']

def test_local_solver_is_real_z3_c(solver_data):
    assert solver_data['tool']=='native_Z3_C_API_not_python_z3py'
    assert solver_data['matched_count']==len(QUERIES)==9

def test_initial_urgent_is_unsatisfiable(solver_data):
    q={x['name']:x['observed'] for x in solver_data['queries']}
    assert q['initial_d5_impossible']=='unsat'

def test_later_urgent_satisfiable(solver_data):
    q={x['name']:x['observed'] for x in solver_data['queries']}
    assert q['later_d5_urgent_possible']=='sat'

def test_restricted_contract_bound_entailment(solver_data):
    q={x['name']:x['observed'] for x in solver_data['queries']}
    assert q['urgent_speed_bound_0p5']=='unsat'

def test_mutated_seven_tenths_refutes_strong_claim(solver_data):
    q={x['name']:x['observed'] for x in solver_data['queries']}
    assert q['modified_vehicle_0p7_breaks_0p5']=='sat'

def test_inconsistent_hypothetical_bundle_rejected(solver_data):
    q={x['name']:x['observed'] for x in solver_data['queries']}
    assert q['hypothetical_stop_and_not_stop_inconsistent']=='unsat'

def test_supplied_reachability_independently_crosschecked(solver_data):
    assert check_supplied_reachability_result(SUPPORT/'stage5_reachability_result.txt',solver_data)['supplied_results_agree_with_new_local_Z3_C_checks']

def test_source_native_results_do_not_enable_physical_claim(source_data,native_data,solver_data):
    r=create_typed_adapter_report(source_data,native_data,solver_data)
    assert r['system_level_physical_claim']=='OPEN'
    assert r['admitted_full_temporal_GR1_model_universal_proofs']==0
    assert 'LINK' in r['premise_status'] and 'OPEN' in r['premise_status']['LINK']

def test_version_change_does_not_promote_stale_native_evidence(source_data,native_data,solver_data):
    states=native_metadata_lifecycle(source_data,native_data,solver_data)['states']
    assert 'TRACK' in states[1]['missing_or_incompatible_nodes']
    assert states[0]['restricted_claim_supported']
    assert not states[1]['restricted_claim_supported']
    assert not states[4]['restricted_claim_supported']
    assert states[5]['restricted_claim_supported']

def test_all_native_temporal_claims_remain_open(source_data,native_data,solver_data):
    states=native_metadata_lifecycle(source_data,native_data,solver_data)['states']
    assert not any(x['native_temporal_model_claim_supported'] for x in states)

def test_output_provenance_requires_source_pin():
    with tempfile.TemporaryDirectory() as d:
        # A plain source file without the bundled Git provenance must fail.
        repo=Path(d); (repo/'examples').mkdir()
        (repo/SOURCE).write_text((REPO/SOURCE).read_text())
        with pytest.raises(RuntimeError):check_source(repo)

def test_native_attestation_is_not_local_rerun(native_data):
    assert native_data['ran_native_Pacti_in_this_environment'] is False

def test_full_exec_and_replay_stays_universal_open(source_data,native_data,solver_data):
    with tempfile.TemporaryDirectory() as d:
        r=execute(REPO,SUPPORT,Path(d))
        assert r['local_Pacti_native_rerun']['native_Pacti_executed_locally'] is False
        assert r['all_unverified_high_claims_remain_open']

"""Independent, automatically rerunnable requirements-based regression tests.

Assertions about the *implementation*, not certification of a road vehicle.
"""
from __future__ import annotations
import json
from copy import deepcopy
from pathlib import Path
import pytest
from experiments.common import ROOT,digest
from experiments.pacti_model import TASKS,ROWS,exact_farkas,exact_countermodel,check_implication,all_checks
from experiments.exp_a import gate,oracle,mutations,external_contract_campaign
from experiments.exp_b import audit_synthetic,suite_gate,reference_suite,transition_campaign,faults
from experiments.exp_c import POLICIES,compare_legacy,compare_typed,case_stats,paired
from experiments.hard import make_cases,greedy,valid,search,milp_reference
from exp_a.finite_calculus.cases import base


def test_external_source_declaration_and_provenance():
    item=json.loads((ROOT/'data/external_pacti/aeb_invariant_fragment.json').read_text())
    assert item['upstream_project']=='Pacti (pacti-org/pacti)'
    assert item['upstream_source'].startswith('https://raw.githubusercontent.com/')
    assert item['commit_sha']=='72dece07032d40d0bb2b65ca7f39096ab37a1f84' # verified upstream GitHub commit
    assert len(item['source_clauses'])>=12
    assert item['deviations_from_upstream']
    assert 'not the full GR(1)' in item['claim_scope']


@pytest.mark.parametrize('name',list(TASKS))
def test_external_contract_backend_semantics(name):
    result=check_implication(name,repeats=1)
    if TASKS[name]['farkas'] is not None:
        assert exact_farkas(name)
        assert result['status']=='checked_exact_rational_implication'
    else:
        assert not exact_farkas(name)
        assert result['status']=='refuted_by_linear_witness'
        assert result['counterexample'] is not None
        assert result['checked_rational_counterexample']
        assert exact_countermodel(name)['verified_exactly_over_all_transcribed_rows']
    assert result['quantifier']!='Qtest' # formal restricted invariant fragment


def test_rational_certificate_tampering_rejected(monkeypatch):
    x=deepcopy(TASKS['urgent_response'])
    x['farkas']={'urgent_stop_u':'1/2','vehicle_upper':'1'}
    monkeypatch.setitem(TASKS,'urgent_response',x)
    assert exact_farkas('urgent_response') is False
    assert check_implication('urgent_response',repeats=1)['status']=='numerical_only_unadmitted'


@pytest.mark.parametrize('case',mutations(),ids=lambda c:c['id'])
def test_multifactor_oracle_and_exact_blocker_explanation(case):
    g=gate(case);r=oracle(case)
    assert g['verdict']==r['verdict']
    assert set(g['blockers'])==r['blockers']
    assert g['verdict'] in ('open','model_refuted','model_relative_supported')


def test_unverified_cross_profile_bridge_cannot_promote():
    c=next(c for c in mutations() if c['id']=='I_unverified_bridge_marker_rejected')
    assert gate(c)['verdict']=='open'
    assert oracle(c)['verdict']=='open'
    assert gate(c)['blockers']


def test_missing_model_link_blocks_component_only_proof():
    c=base();c['model_links']['perception']['mapping'].pop('s0')
    assert gate(c)['verdict']=='open'
    assert oracle(c)['verdict']=='open'


def test_external_proof_fragment_not_promoted(tmp_path):
    for r in external_contract_campaign(tmp_path):
        assert r['model_relative_system_claim']=='open'
        assert 'total_model_link' in r['mandatory_model_level_blockers']


def test_real_vs_synthetic_separation():
    checked=audit_synthetic()
    assert len(checked)==360
    from collections import Counter
    d=Counter(z['status'] for z in checked)
    assert d=={'pass':285,'not_applicable':73,'unknown':1,'fail':1}
    assert set(z['claim_kind'] for z in checked)=={'Qtest'}
    assert set(z['source'] for z in checked)=={'SYNTHETIC_1D'}


def test_eight_version_scope_transitions():
    recs=audit_synthetic()
    states,old,new,ledger=transition_campaign(recs)
    assert len(states)==8
    assert states[0]['suite_verdict']=='pass'
    assert states[1]['suite_verdict']=='open'
    assert states[4]['suite_verdict']=='open'
    assert all(not x['universal_model_supported'] for x in states)
    assert all(suite_gate(q,ledger)['universal_model_supported'] is False for q in (old,new))


def test_independent_19_evidence_fault_mutations():
    recs=audit_synthetic();_,_,new,ledger=transition_campaign(recs)
    x=faults(recs,new,ledger)
    assert len(x)>=19
    assert all(z['agreement'] for z in x)
    assert {z['name'] for z in x}>={'duplicate_required_run_id','forged_payload_with_old_integrity_flag',
                                    'duplicate_conflicting_same_run','no_trigger','wrong_quantifier'}


def test_synthetic_suite_unique_witness_denominator():
    recs=audit_synthetic();_,_,req,ledger=transition_campaign(recs)
    with pytest.raises(ValueError):suite_gate(req+req[:1],ledger)
    with pytest.raises(ValueError):reference_suite(req+req[:1],ledger)


def test_compare_four_policies_on_each_cohort():
    for cohort,runner in (('legacy',compare_legacy),('typed',compare_typed)):
        rows,_=runner(limit=3)
        assert len(rows)==12
        assert len({r['case_id'] for r in rows})==3
        assert {r['policy'] for r in rows}==set(POLICIES)
        assert not any(r['incorrect_promotion'] for r in rows)
        assert len(paired(rows,cohort))==12
        assert len([x for x in case_stats(rows,cohort) if x['stratum']=='all'])==4


@pytest.mark.parametrize('idx',[0,3,5,8,9])
def test_independent_milp_and_budgeted_planners(idx):
    c=make_cases()[idx];ref=milp_reference(c)
    if ref['status']=='optimal':
        assert valid(c,ref['ids'])
        for policy in ('exact','screened','anytime'):
            z=search(c,0.05,policy)
            assert not z['best_cost'] or z['best_cost']>=ref['cost']-1e-6
            if z['best_cost'] is not None:
                assert valid(c,z['ids'])
                assert z['status'] in ('complete','time_limit_censored')
    elif ref['status']=='infeasible':
        assert not valid(c,range(c['n_actions']))
        assert search(c,0.05,'screened')['status']=='proved_infeasible_by_optimistic_screen'


def test_executable_release_has_no_human_study_by_default():
    # May contain discussion of exclusion; no participant tooling.
    assert not (ROOT/'study').exists()
    assert not (ROOT/'src/exp_c/participant.py').exists()


def test_all_alternative_branch_blockers_match_independent_reference():
    from experiments.exp_a import constructed_campaign,single_factor_mutations
    allcases=constructed_campaign()+single_factor_mutations()+mutations()
    nopen=0
    for c in allcases:
        x=gate(c);r=oracle(c)
        if x['verdict']!='open':continue
        nopen+=1
        got={(z['branch'],tuple(z['profile']),tuple(z['missing'])) for z in x['alternative_branches']}
        expected={(z['branch'],tuple(z['profile']),tuple(sorted(z['blockers']))) for z in r['branches']}
        assert got==expected,c['id']
    assert nopen==180

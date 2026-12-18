from copy import deepcopy
from exp_a.finite_calculus.cases import base,cases,extended_cases,constructed_campaign
from exp_a.finite_calculus.mutations import campaign
from exp_a.finite_calculus.engine import qualify,minimal_portfolios,obligation_graph
from exp_a.finite_calculus.semantic_oracle import reference_verdict,reference_portfolios,reference_required_leaves


def test_manuscript_constructed_expectations():
    for c in cases()+extended_cases()+campaign():
        assert qualify(c)['verdict']==c['expected'],c['id']


def test_gate_agrees_with_independent_semantics():
    for c in constructed_campaign()+campaign():
        assert qualify(c)['verdict']==reference_verdict(c),c['id']


def test_joint_portfolio_reference():
    for c in cases()+extended_cases():
        assert minimal_portfolios(c)['portfolios']==reference_portfolios(c),c['id']


def test_backwards_leaves_independent_reference():
    for c in cases()+extended_cases():
        for b in c['branches']:
            for atom in c['scope_atoms']:
                assert reference_required_leaves(c,b,atom)<=set(obligation_graph(c,b,atom)['derived_leaves']),c['id']


def test_individual_certificates_cannot_prove_joint_auxiliary():
    c=base()
    for e in c['evidence']:
        if e['judgment']=='AUX_B':e['status']='inconclusive'
    assert qualify(c)['verdict']=='open'
    assert reference_verdict(c)=='open'
    assert qualify(base())['verdict']=='model_relative_supported'


def test_proposed_task_does_not_count_as_acquired():
    c=next(z for z in extended_cases() if z['id']=='X_joint_pair')
    assert qualify(c)['verdict']=='open'
    assert len(minimal_portfolios(c)['portfolios'])==1
    assert len(minimal_portfolios(c)['portfolios'][0]['actions'])==2


def test_historical_proof_keeps_historical_fingerprint():
    c=deepcopy(base());e=c['evidence'][0]
    assert e['versions']=={'perception':'p1'}
    c['claim']['versions']['perception']='p2'
    assert e['status']=='proved'
    assert qualify(c)['verdict']=='open'


def test_non_circular_composition_does_not_inspect_system_trace_response():
    c=base();c['system_traces'][0]['response_ms']=None
    # Contract-only implication does NOT inspect the system trace, but the
    # separate causal-interface correspondence MUST detect missing response.
    assert qualify(c)['verdict']=='open'
    c['model_counterexamples']=[{'scope':'day','validated':True,'same_model':True,'violation':True}]
    assert qualify(c)['verdict']=='model_refuted'

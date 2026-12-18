import pytest
from exp_a.typed_inference.cases import curate,generated
from exp_a.typed_inference.mutations import mutants
from exp_a.typed_inference.calculus import qualify,minimal_portfolios,derive_obligations
from exp_a.typed_inference.semantic_oracle import semantic_verdict,reference_portfolios

@pytest.mark.parametrize('case',curate()+mutants(),ids=lambda c:c['id'])
def test_typed_semantic_oracle_and_declared_expectation(case):
    expected=case.get('declared_expected_verdict',case.get('expected'))
    assert qualify(case)['verdict']==expected
    assert semantic_verdict(case)==expected
    assert minimal_portfolios(case)['portfolios']==reference_portfolios(case)['portfolios']

def test_joint_certificates_both_required():
    c=curate()[1]
    assert minimal_portfolios(c)['portfolios'][0]['actions']==['attempt_aux_detection','attempt_aux_control']
    assert any('aux_detection' in x['unproven_leaves'] for x in derive_obligations(c))

def test_mutating_redundant_proof_keeps_claim():
    c=next(c for c in mutants() if c['mutation']=='redundant_cert_corruption')
    assert semantic_verdict(c)=='model_relative_supported'

def test_random_renaming_preserves_reference():
    for c in generated(repetitions=2):
        assert qualify(c)['verdict']==semantic_verdict(c)

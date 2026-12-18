import json
from pathlib import Path
from exp_c.gate_study.policies import POLICIES,choose
from exp_c.gate_study.gate_study import run_gate_study
from exp_c.gate_study.runner import compare,read_cases

def test_all_policies_can_run_on_constructed_case():
    c=read_cases()[0]
    data,events=compare(c,oracle=False)
    assert set(row['policy'] for row in data)==set(POLICIES)
    assert all(row['reference_verdict']==row['final_verdict'] for row in data)

def test_gate_reference_and_mutation_ablation():
    checks,ablations=run_gate_study()
    assert len(checks)>=35
    assert all(x['agree'] for x in checks)
    assert any(x['unsupported_promotion'] for x in ablations)

def test_screened_policies_can_use_shared_infeasibility_oracle():
    for c in read_cases()[:10]:
        for policy in POLICIES:
            selected,decision=choose(c,policy,max_expansions=24)
            assert selected is None or selected in {x['id'] for x in c['actions']}
            assert 'decision' in decision

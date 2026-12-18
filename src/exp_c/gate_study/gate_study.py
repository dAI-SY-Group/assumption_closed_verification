"""Gate correctness checked against independent A finite semantics.

Ablations are DIAGNOSTIC BROKEN RULES, NOT conventional assurance baselines.
"""
from copy import deepcopy
from collections import Counter
from exp_a.typed_inference.cases import curate
from exp_a.typed_inference.mutations import mutants
from exp_a.typed_inference.calculus import qualify
from exp_a.typed_inference.semantic_oracle import semantic_verdict


def broken_ablation(case,guard):
    c=deepcopy(case)
    if guard=='ignore_version_dependencies':
        for e in c['evidence']:e['dependencies']={}
        for b in c['branches']:
            for r in b['rules']:r['dependencies']={}
    elif guard=='ignore_evidence_quantifier':
        for e in c['evidence']:e['kind']='universal_model'
    elif guard=='ignore_artifact_integrity':
        for e in c['evidence']:e['integrity']=True;e['certificate_checked']=True
    elif guard=='ignore_model_link_nonresponse':
        for b in c['branches']:
            for r in b['rules']:
                if r['type']=='model_link':r['covers_nonresponse']=True
    elif guard=='ignore_scope_coverage':
        for e in c['evidence']:e['scope_atoms']=list(c['scope_atoms'])
    elif guard=='ignore_assumption_closure':
        for b in c['branches']:
            for r in b['rules']:
                if r['type']=='contract_composition':
                    r['assumptions_enumerated']=True
                    r['premises']=[p for p in r['premises'] if p!='assumption_closed']
    elif guard=='ignore_clock_interpretation':
        for e in c['evidence']:e['clock']=c['clock']
    elif guard=='ignore_odd_observability':
        c['observability']={s:'established' for s in c['scope_atoms']}
    elif guard=='promote_inconclusive_to_proved':
        for e in c['evidence']:
            if e['status']=='inconclusive':e['status']='proved'
    else:raise ValueError(guard)
    return c


def run_gate_study():
    cases=curate()+mutants()
    guards=('ignore_version_dependencies','ignore_evidence_quantifier','ignore_artifact_integrity',
            'ignore_model_link_nonresponse','ignore_scope_coverage','ignore_assumption_closure',
            'ignore_clock_interpretation','ignore_odd_observability','promote_inconclusive_to_proved')
    checks=[];ablations=[]
    for case in cases:
        truth=semantic_verdict(case)
        actual=qualify(case)['verdict']
        checks.append({'case_id':case['id'],'family':case['family'],'independent_semantics':truth,
                       'candidate_gate':actual,'agree':truth==actual,'false_positive':actual=='model_relative_supported' and truth!='model_relative_supported'})
        if truth!='open':continue
        for guard in guards:
            broken=broken_ablation(case,guard)
            status=qualify(broken)['verdict']
            ablations.append({'case_id':case['id'],'diagnostic_ablation':guard,
                              'reference':truth,'broken_rule_output':status,
                              'unsupported_promotion':status=='model_relative_supported'})
    if not all(x['agree'] for x in checks):raise AssertionError('typed gate != independent semantics')
    return checks,ablations

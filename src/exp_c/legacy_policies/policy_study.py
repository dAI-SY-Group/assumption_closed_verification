"""Matched verification policies over typed deficit cases.

The scripted proof backend is deliberately hidden from every policy, while
all policies receive the same evidence and the SAME strict acceptance gate.
Do not interpret synthetic cost as engineer time or backend WCET.
"""
from __future__ import annotations
import hashlib,random
from copy import deepcopy
from itertools import combinations
from time import perf_counter
from exp_a.finite_calculus.cases import base,action,certificate
from exp_a.finite_calculus.engine import qualify,minimal_portfolios
from exp_a.finite_calculus.semantic_oracle import reference_verdict,_semantic_truth

POLICIES=('impact_screened','exact_joint','joint_screened','joint_anytime')
SEEDS=(20261113,20261114,20261115)


def policy_cases(n=48):
    kinds=(('AUX_A','AUX_B'),('B1','B2'),('K2','I12'),('L1','T1'),
           ('D1','D2'),('B2','K2'),('AUX_A','AUX_B','I12'),('VCT','K2','D1'))
    cases=[]
    for i in range(n):
        c=base();c['id']='C9_%03d'%i;c['family']='typed_'+str(i%len(kinds))
        missing=kinds[i%len(kinds)]
        c['evidence']=[e for e in c['evidence'] if e['judgment'] not in missing]
        a=[]
        for k,j in enumerate(missing):
            # Two techniques can target the same proposition, allowing
            # useful outcome-sensitive replanning after a timeout.
            a += [action(j,id=f'{j}_m1',cost=round(.75+(i%4)*.30+k*.12,3)),
                  action(j,id=f'{j}_m2',cost=round(2.15+(i%3)*.25+k*.20,3),resource='alternate')]
        if i%7==0:  # verified closure counterexample; no successful K2 proof
            c['system_traces'][0]['arrival_gap_ms']=20
            c['verification_traces']['controller']['c0']['arrival_gap_ms']=20
        if i%9==0:  # no certificate can make this stale link total on unchanged model
            c['model_links']['perception']['mapping'].pop('s0')
        c['actions']=a
        cases.append(c)
    return cases


def task_true(case,a):
    # Scripted truth oracle is not visible to planning policies.
    for b in case['branches']:
        if all(_semantic_truth(case,atom,b,a['judgment']) for atom in a['scope']):return True
    return False


def hidden_outcome(case,a,seed):
    if not task_true(case,a):return 'refuted'
    h=int.from_bytes(hashlib.sha256(f"{case['id']}|{a['id']}|{seed}".encode()).digest()[:2],'big')
    if a.get('resource')!='alternate' and h%7==0:return 'inconclusive'
    if h%23==0:return 'invalid'
    return 'proved'


def initial_optimistic_possible(case):
    return qualify(case,hypothetical=case['actions'])['verdict'] in ('candidate_feasible','model_relative_supported')


def pick_action(case,policy,max_anytime_subsets=64):
    remaining=case['actions']
    if not remaining:return None,'catalog_exhausted',0
    # Shared sound optimistic screen for impact and screened-joint policies.
    if policy in ('impact_screened','joint_screened','joint_anytime') and not initial_optimistic_possible(case):
        return None,'optimistically_infeasible',0
    if policy=='impact_screened':
        # Partial-progress heuristic: cheapest unsettled typed leaf; no claim
        # of joint sufficiency based on a singleton's apparent improvement.
        return min(remaining,key=lambda x:(x['cost_units'],x['id'])),'impact_cost_heuristic',0
    if policy=='joint_anytime' and len(remaining)>6:
        # Published fixed expansion budget (the full one-factor prototype does
        # not claim to solve huge catalogs); fallback is valid but incomplete.
        return min(remaining,key=lambda x:(x['cost_units'],x['id'])),'anytime_budget_fallback',max_anytime_subsets
    plans=minimal_portfolios(case)
    if plans['portfolios']:
        selected=set(plans['portfolios'][0]['actions'])
        valid=[a for a in remaining if a['id'] in selected]
        return min(valid,key=lambda x:(x['cost_units'],x['id'])),'globally_sufficient_portfolio',plans['subsets_evaluated']
    return None,'no_catalog_representable_joint_plan',plans['subsets_evaluated']


def reference_attainable(case,seed):
    augmented=deepcopy(case)
    for a in case['actions']:
        if hidden_outcome(case,a,seed)=='proved':
            augmented['evidence'].append(certificate(a['judgment'],scope=a['scope'],id='future_'+a['id'],version=a['versions']))
    return reference_verdict(augmented)=='model_relative_supported'


def run_policy(original,policy,seed):
    c=deepcopy(original);history=[];total_planning=0.;reason=''
    for step in range(len(c['actions'])+1):
        actual=qualify(c)
        if actual['verdict']=='model_relative_supported':reason='qualified';break
        if not c['actions']:reason='catalog_exhausted';break
        start=perf_counter();action_selected,decision,search_count=pick_action(c,policy)
        total_planning+=perf_counter()-start
        if action_selected is None:reason=decision;break
        outcome=hidden_outcome(original,action_selected,seed)
        history.append({'case_id':c['id'],'policy':policy,'seed':seed,'step':step,
                        'task':action_selected['id'],'judgment':action_selected['judgment'],
                        'outcome':outcome,'nominal_cost':action_selected['cost_units'],
                        'selection':decision,'search_expansions':search_count})
        c['actions']=[a for a in c['actions'] if a['id']!=action_selected['id']]
        if outcome=='proved':
            e=certificate(action_selected['judgment'],action_selected['scope'],id='acquired_'+action_selected['id'],
                          version=action_selected['versions'])
            c['evidence'].append(e)
        elif outcome=='refuted':
            # Counterexample to an *auxiliary proof target*, not necessarily
            # the entire system response property. Keep the top claim open.
            pass
    else:raise AssertionError('policy exceeded finite task catalog')
    observed=qualify(c)['verdict'];reference=reference_verdict(c)
    if observed!=reference:raise AssertionError('independent typed gate conflict')
    return {'case_id':c['id'],'family':c['family'],'policy':policy,'seed':seed,
            'claim_status':observed,'correct_reference':reference,
            'n_attempts':len(history),'cost_units':round(sum(x['nominal_cost'] for x in history),3),
            'n_inconclusive':sum(x['outcome']=='inconclusive' for x in history),
            'n_invalid':sum(x['outcome']=='invalid' for x in history),
            'n_refuted':sum(x['outcome']=='refuted' for x in history),
            'stopped':reason,'planning_cpu_wall_s':round(total_planning,6)},history

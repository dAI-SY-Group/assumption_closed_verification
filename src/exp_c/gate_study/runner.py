"""Matched, no-human Experiment C v2 computational evaluation.

Independently checks final claims using Experiment A reference (finite model).
All deployable policies use one identical evidence gate and hidden proof service.
The C-v2 gate study is conducted separately against independent typed semantics.
"""
from __future__ import annotations
import argparse,csv,json,hashlib,platform
from collections import Counter,defaultdict
from copy import deepcopy
from pathlib import Path
from time import perf_counter

from exp_a.model import validate_case
from exp_a.planner import qualify
from exp_a.reference import gold_qualification
from exp_c.service import HiddenService,current_case,accepted_from,refutation_from
from exp_c.runner import ceiling
from .policies import POLICIES,choose
from .gate_study import run_gate_study
from .solver_costs import measure_solver

ROOT=Path(__file__).resolve().parents[2]
SEEDS=(20261113,20261114,20261115,20261116,20261117)


def read_cases():
    paths=(ROOT/'fixtures/curated_cases.jsonl',ROOT/'fixtures/generated_cases.jsonl')
    return [validate_case(json.loads(line)) for f in paths for line in f.read_text().splitlines() if line.strip()]


def csv_out(path,records):
    if not records:return
    with Path(path).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader();writer.writerows(records)


def json_out(path,obj):
    Path(path).write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n')


def cost_variant(case,kind):
    case=deepcopy(case)
    for a in case['actions']:
        original=float(a['estimated_cost'])
        if kind=='original':new=original
        elif kind=='uniform':new=2.0
        elif kind=='heterogeneous':
            h=hashlib.sha256((case['id']+'|'+a['id']).encode()).digest()[0]
            new=original*(.25+3.5*(h/255.0))
        else:raise ValueError(kind)
        a['estimated_cost']=round(max(.01,new),3)
    return case


def run_one_policy(case,policy,service,*,max_expansions=96,attempt_budget=None):
    attempted=set();proved=set();accepted=[];refutations=[];history=[]
    total_planning_s=0.;total_service_s=0.;stop_reason=''
    for step in range(len(case['actions'])+1):
        view=current_case(case,attempted,proved,accepted,refutations)
        if qualify(view)['verdict']=='model_relative_supported':
            stop_reason='first_correct_qualification';break
        if len(attempted)==len(case['actions']):
            stop_reason='all_attempts_exhausted';break
        t=perf_counter();selected,decision=choose(view,policy,max_expansions=max_expansions)
        total_planning_s+=perf_counter()-t
        if selected is None:
            stop_reason=decision['decision'];break
        action=next(a for a in case['actions'] if a['id']==selected)
        consumed=sum(h['result']['actual_cost_units'] for h in history)
        if attempt_budget is not None and consumed+action['estimated_cost']>attempt_budget:
            stop_reason='estimated_next_attempt_exceeds_budget';break
        if selected in attempted:raise AssertionError('attempt repeated')
        t=perf_counter();result=service.result_for(action)
        total_service_s+=perf_counter()-t
        attempted.add(selected)
        if result['outcome']=='proved':
            proved.add(selected);accepted.append(accepted_from(action,result))
        elif result['outcome']=='refuted':
            refutations.extend(refutation_from(action,result))
        history.append({'case_id':case['id'],'policy':policy,'step':step+1,
                        'action_id':selected,'decision':decision,'result':result})
    else:
        raise AssertionError('policy did not halt')
    final=current_case(case,attempted,proved,accepted,refutations)
    verdict=qualify(final)['verdict'];reference=gold_qualification(final)
    if verdict!=reference:raise AssertionError('common evidence gate differs from independent A reference')
    return {'case_id':case['id'],'family':case['family'],'policy':policy,
            'qualified':verdict=='model_relative_supported','final_verdict':verdict,
            'reference_verdict':reference,
            'incorrect_promotion':verdict=='model_relative_supported' and reference!='model_relative_supported',
            'cost_units':round(sum(e['result']['actual_cost_units'] for e in history),3),
            'n_attempts':len(history),'n_refuted':sum(x['result']['outcome']=='refuted' for x in history),
            'n_inconclusive':sum(x['result']['outcome']=='inconclusive' for x in history),
            'n_invalid':sum(x['result']['outcome']=='invalid' for x in history),
            'stop_reason':stop_reason,'planning_seconds':round(total_planning_s,7),
            'script_service_seconds':round(total_service_s,7),
            'budget_exceeded_after_attempt':attempt_budget is not None and sum(e['result']['actual_cost_units'] for e in history)>attempt_budget},history


def compare(case,seed=20261113,mode='original',max_expansions=96,attempt_budget=None,oracle=True):
    c=cost_variant(case,mode)
    service=HiddenService(c,seed=seed)
    posthoc=ceiling(c,service) if oracle else {'attainable':None,'clairvoyant_min_cost_units':None,'n_viable_portfolios':None}
    rows=[];history=[]
    for policy in POLICIES:
        row,events=run_one_policy(c,policy,service,max_expansions=max_expansions,attempt_budget=attempt_budget)
        row.update({'seed':seed,'cost_mode':mode,'attainable':posthoc['attainable'],
                    'hindsight_lower_bound_units':posthoc['clairvoyant_min_cost_units'],
                    'attempt_budget':attempt_budget,'anytime_max_expansions':max_expansions,
                    'regret_cost_units':(round(row['cost_units']-posthoc['clairvoyant_min_cost_units'],3)
                                         if row['qualified'] and posthoc['clairvoyant_min_cost_units'] is not None else None)})
        rows.append(row);history+=events
    return rows,history


def summary(rows):
    agg=[]
    for policy in POLICIES:
        for stratum in ('all','attainable','unattainable','reference_not_computed'):
            x=[r for r in rows if r['policy']==policy and
               (stratum=='all' or (stratum=='attainable' and r['attainable'] is True) or
                (stratum=='unattainable' and r['attainable'] is False) or
                (stratum=='reference_not_computed' and r['attainable'] is None))]
            if not x:continue
            agg.append({'policy':policy,'stratum':stratum,'n_cases':len(x),
                        'qualified':sum(r['qualified'] for r in x),
                        'incorrect_promotions':sum(r['incorrect_promotion'] for r in x),
                        'attempts':sum(r['n_attempts'] for r in x),
                        'cost_units':round(sum(r['cost_units'] for r in x),3),
                        'planning_seconds':round(sum(r['planning_seconds'] for r in x),4),
                        'stop_reasons':dict(Counter(r['stop_reason'] for r in x))})
    return agg


def conduct(out,*,limit=None,seed=SEEDS[0],sensitivity=True,oracle=True,attempt_budget=None,max_expansions=96):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    allcases=read_cases()
    cases=allcases[:limit] if limit else allcases
    results=[];events=[]
    for i,c in enumerate(cases):
        x,h=compare(c,seed,max_expansions=max_expansions,attempt_budget=attempt_budget,oracle=oracle)
        results+=x;events+=h
        if (i+1)%48==0:print(f'C v2 compared {i+1}/{len(cases)} cases',flush=True)
    csv_out(out/'policies_v2.csv',results)
    with (out/'attempts_v2.jsonl').open('w') as f:
        for e in events:f.write(json.dumps(e,sort_keys=True)+'\n')
    aggregate=summary(results);json_out(out/'policy_strata_v2.json',aggregate)
    gates,ablations=run_gate_study()
    csv_out(out/'gate_semantics_v2.csv',gates)
    csv_out(out/'diagnostic_gate_ablations_v2.csv',ablations)
    solver_rows,solver_info=measure_solver(cases,seed=seed,limit=72,repeats=3)
    if solver_rows:csv_out(out/'measured_finite_solver_calls.csv',solver_rows)
    # Sensitivity is a deterministic subset of case structures, not a sample of
    # independent engineering projects, and uses no future oracle in decisions.
    sr=[]
    if sensitivity:
        subset=cases[:24]+cases[24:48] if len(cases)>48 else cases
        for ss in SEEDS:
            for regime in ('original','uniform','heterogeneous'):
                data=[]
                for c in subset:
                    x,_=compare(c,seed=ss,mode=regime,oracle=False,max_expansions=max_expansions,attempt_budget=attempt_budget)
                    data+=x
                sr += [{**a,'seed':ss,'cost_mode':regime} for a in summary(data) if a['stratum']=='all']
        csv_out(out/'sensitivity_v2.csv',sr)
    elif (out/'sensitivity_v2.csv').is_file():
        # The standard fast reproduction reuses the bundled deterministic
        # five-seed sensitivity results. The separate full command can
        # regenerate them from scratch (takes longer on limited CPUs).
        with (out/'sensitivity_v2.csv').open(newline='') as frozen:
            sr=list(csv.DictReader(frozen))
        keys={(r['seed'],r['cost_mode']) for r in sr}
        if keys!={(str(seed),mode) for seed in SEEDS for mode in ('original','uniform','heterogeneous')}:
            raise ValueError('Frozen sensitivity matrix has missing or unexpected seed-cost combinations')
        if len(sr)!=len(SEEDS)*3*len(POLICIES):
            raise ValueError('Frozen sensitivity matrix has an incorrect number of policy summary rows')
    report={'experiment':'C_v2_policy_efficiency_separate_from_gate_correctness',
            'n_unique_cases':len(cases),'policy_count':len(POLICIES),
            'n_policy_case_rows':len(results),'all_policy_claims_oracle_consistent':all(not r['incorrect_promotion'] for r in results),
            'policy_strata':aggregate,'gate_cases':len(gates),
            'gate_reference_agreement':sum(x['agree'] for x in gates),
            'gate_diagnostic_ablations':len(ablations),
            'gate_ablations_with_unsupported_promotion':sum(x['unsupported_promotion'] for x in ablations),
            'measured_solver_microbenchmark':solver_info,
            'sensitivity_rows':len(sr),'sensitivity_cases_per_run':min(48,len(cases)),
            'sensitivity_scope':'five scripted proof-outcome seeds x three cost regimes on same constructed case structures',
            'sensitivity_reused_from_frozen_file':bool(not sensitivity and sr),
            'external_formal_instances_translated_and_validated':0}
    json_out(out/'summary_v2.json',report)
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='results/gate_study');p.add_argument('--limit',type=int)
    p.add_argument('--seed',type=int,default=SEEDS[0]);p.add_argument('--no-sensitivity',action='store_true')
    p.add_argument('--no-hindsight',action='store_true');p.add_argument('--attempt-budget',type=float)
    p.add_argument('--anytime-expansions',type=int,default=96)
    a=p.parse_args()
    s=conduct(a.output,limit=a.limit,seed=a.seed,sensitivity=not a.no_sensitivity,
              oracle=not a.no_hindsight,attempt_budget=a.attempt_budget,max_expansions=a.anytime_expansions)
    print(json.dumps({k:v for k,v in s.items() if k not in ('policy_strata','limitations')},indent=2))
if __name__=='__main__':main()

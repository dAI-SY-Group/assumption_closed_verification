"""Experiment C: four matched online policies on two distinct cohorts.

Evidence-gate correctness is established in A, NOT inferred by comparing policies
that all use the same gate. Hidden scripted outcomes are never exposed to online
policies. External contract backend timings are a separate measured task cohort.
"""
from __future__ import annotations
from collections import Counter, defaultdict
import csv
from pathlib import Path
from statistics import median
import math
from .common import ROOT, write_csv, write_json, write_jsonl, read_jsonl
from .hard import run_stress, valid
from .pacti_model import all_checks
from exp_c.gate_study.runner import read_cases, compare, summary as legacy_summary, cost_variant
from exp_c.gate_study.policies import POLICIES as LEGACY_POLICIES
from exp_c.legacy_policies.policy_study import (policy_cases, run_policy, reference_attainable,
                                    POLICIES as TYPED_POLICIES)

assert LEGACY_POLICIES == TYPED_POLICIES
POLICIES=tuple(LEGACY_POLICIES)


def case_stats(rows,cohort):
    by_policy={p:[r for r in rows if r['policy']==p] for p in POLICIES}
    out=[]
    for p,rs in by_policy.items():
        for strata in ('all','attainable','unattainable'):
            selected=[r for r in rs if strata=='all' or
                      bool(r['attainable'])==(strata=='attainable')]
            if not selected:continue
            costs=[float(r['cost_units']) for r in selected]
            out.append({'cohort':cohort,'policy':p,'stratum':strata,'n_cases':len(selected),
                        'qualified':sum(r['qualified'] for r in selected),
                        'incorrect_promotion':sum(r['incorrect_promotion'] for r in selected),
                        'attempts':sum(r['n_attempts'] for r in selected),
                        'total_assigned_units':round(sum(costs),3),
                        'median_assigned_units_per_case':round(median(costs),3),
                        'minimum_assigned_units_per_case':round(min(costs),3),
                        'maximum_assigned_units_per_case':round(max(costs),3),
                        'planning_wall_s_total':round(sum(r['planning_seconds'] for r in selected),6),
                        'stopping_reasons':dict(Counter(r['stop_reason'] for r in selected))})
    return out


def paired(rows,cohort):
    by=defaultdict(dict)
    for r in rows:by[r['case_id']][r['policy']]=r
    out=[]
    for id,group in sorted(by.items()):
        if set(group)!=set(POLICIES):raise AssertionError('not all policies on same case')
        baseline=group['impact_screened']
        for p in POLICIES:
            z=group[p]
            if z['attainable']!=baseline['attainable']:
                raise AssertionError('different access to hidden attainment oracle')
            out.append({'cohort':cohort,'case_id':id,'family':z['family'],
                        'stratum':'attainable' if z['attainable'] else 'unattainable',
                        'policy':p,'delta_cost_vs_impact_units':round(z['cost_units']-baseline['cost_units'],3),
                        'delta_attempts_vs_impact':z['n_attempts']-baseline['n_attempts'],
                        'policy_supported':z['qualified'],'baseline_supported':baseline['qualified']})
    return out


def compare_legacy(seed=20261113,limit=None,mode='original',attempt_budget=None):
    cases=read_cases(); cases=cases[:limit] if limit is not None else cases
    rows=[];hist=[]
    for k,case in enumerate(cases):
        r,h=compare(case,seed=seed,mode=mode,oracle=True,
                    max_expansions=96,attempt_budget=attempt_budget)
        for z in r:
            if z['incorrect_promotion'] or (z['qualified'] and not z['attainable']):
                raise AssertionError('invalid posthoc qualification')
            rows.append({'cohort':'legacy264','case_id':z['case_id'],'family':z['family'],
                'policy':z['policy'],'seed':seed,'cost_mode':mode,
                'attainable':z['attainable'],'qualified':z['qualified'],
                'incorrect_promotion':z['incorrect_promotion'],'cost_units':z['cost_units'],
                'n_attempts':z['n_attempts'],'n_refuted':z['n_refuted'],
                'n_inconclusive':z['n_inconclusive'],'n_invalid':z['n_invalid'],
                'stop_reason':z['stop_reason'],'planning_seconds':z['planning_seconds'],
                'hindsight_lower_bound_units':z['hindsight_lower_bound_units']})
        hist.extend({'cohort':'legacy264',**e} for e in h)
    return rows,hist


def compare_typed(seed=20261113,limit=None):
    cases=policy_cases(limit or 48);rows=[];hist=[]
    for case in cases:
        attainable=reference_attainable(case,seed)
        for p in POLICIES:
            z,h=run_policy(case,p,seed)
            qualified=z['claim_status']=='model_relative_supported'
            if qualified and not attainable:raise AssertionError('typed false support')
            rows.append({'cohort':'typed48','case_id':z['case_id'],'family':z['family'],
                'policy':p,'seed':seed,'cost_mode':'original',
                'attainable':attainable,'qualified':qualified,
                'incorrect_promotion':qualified and not attainable,
                'cost_units':z['cost_units'],'n_attempts':z['n_attempts'],
                'n_refuted':z['n_refuted'],'n_inconclusive':z['n_inconclusive'],
                'n_invalid':z['n_invalid'],'stop_reason':z['stopped'],
                'planning_seconds':z['planning_cpu_wall_s'],
                'hindsight_lower_bound_units':None})
            hist.extend({'cohort':'typed48',**e} for e in h)
    return rows,hist


def make_sensitivity():
    """Three scripted seeds, two legacy cost regimes, held by case family."""
    out=[]; seed_list=(20261113,20261114,20261115)
    for seed in seed_list:
        for mode in ('original','heterogeneous'):
            r,_=compare_legacy(seed=seed,limit=24,mode=mode)
            out.extend([{**x,'seed':seed,'cost_mode':mode,'dependent_repeated_cases':True}
                        for x in case_stats(r,'legacy24_sensitivity') if x['stratum']=='all'])
        rt,_=compare_typed(seed=seed,limit=24)
        out.extend([{**x,'seed':seed,'cost_mode':'original','dependent_repeated_cases':True}
                    for x in case_stats(rt,'typed24_sensitivity') if x['stratum']=='all'])
    return out


def external_backend_measured():
    original=all_checks(repeats=7)
    return [dict(x, task_id=x['task'],type='Pacti_source_invariant_fragment',
                 upstream_system_proof=False, observations_not_human_hours=True) for x in original]


def run(out,run_sensitivity=True):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    print('C: executing legacy cohort x four policies',flush=True)
    old,old_history=compare_legacy()
    print('C: executing typed cohort x four policies',flush=True)
    new,new_history=compare_typed()
    write_csv(out/'policy_all_cohorts.csv',old+new)
    write_jsonl(out/'attempt_histories.jsonl',old_history+new_history)
    aggregate=case_stats(old,'legacy264')+case_stats(new,'typed48')
    pairs=paired(old,'legacy264')+paired(new,'typed48')
    write_csv(out/'policy_strata.csv',aggregate)
    write_csv(out/'paired_case_differences.csv',pairs)
    print('C: executing hard timed stress + independent MILP reference',flush=True)
    hard_cases,hard_results=run_stress()
    write_jsonl(out/'hard_inputs.jsonl',hard_cases)
    write_csv(out/'anytime_budgets_and_censoring.csv',hard_results)
    print('C: measuring external contract proof tasks',flush=True)
    external=external_backend_measured()
    write_json(out/'measured_external_contract_backend.json',external)
    if run_sensitivity:
        print('C: 3 seeds x multiple cost regimes; dependent sensitivity',flush=True)
        sensitivity=make_sensitivity()
        write_csv(out/'cost_and_seed_sensitivity.csv',sensitivity)
    else:
        previous=out/'cost_and_seed_sensitivity.csv'
        if previous.is_file():
            with previous.open(newline='',encoding='utf-8') as stream:
                sensitivity=list(csv.DictReader(stream))
            assert len(sensitivity)==36, 'frozen sensitivity must contain 3 seeds x (2+1) regimes x 4 policies'
        else:
            sensitivity=[]
    summary={
      'primary_legacy_cases':len({z['case_id'] for z in old}),
      'primary_typed_cases':len({z['case_id'] for z in new}),
      'policy_count_in_both_cohorts':len(POLICIES),
      'policy_names':list(POLICIES),
      'legacy_reference_attainable':sum(r['attainable'] for r in old if r['policy']==POLICIES[0]),
      'typed_reference_attainable':sum(r['attainable'] for r in new if r['policy']==POLICIES[0]),
      'incorrect_model_relative_promotions':sum(r['incorrect_promotion'] for r in old+new),
      'policy_strata':aggregate,
      'independent_hard_milp_cases':len(hard_cases),
      'hard_planning_budget_rows':len(hard_results),
      'hard_censored':sum(r['plan_status']=='time_limit_censored' for r in hard_results),
      'external_linear_implication_tasks_measured':len(external),
      'external_rational_implications_checked':sum(z['checked_rational_certificate'] for z in external),
      'external_model_mutation_witnesses':sum(z['status']=='refuted_by_linear_witness' for z in external),
      'sensitivity_rows':len(sensitivity),
      'sensitivity_reused_from_frozen_table':not run_sensitivity and bool(sensitivity),
    }
    write_json(out/'c_summary.json',summary)
    return summary

if __name__=='__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else str(ROOT/'results/C'),
        run_sensitivity='--skip-sensitivity' not in sys.argv)

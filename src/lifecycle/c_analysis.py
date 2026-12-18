"""Matched-budget, family- and attainability-stratified C diagnostics.

Ten hard catalogs are one experimental unit each; 4 policies x 3 matched
budgets give repeated observations, not 120 independent projects. Independent
HiGHS MILP is an optimization reference for restricted monotone set cover only.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from statistics import median,mean
from pathlib import Path
from time import perf_counter,process_time
import csv,json
from experiments.common import ROOT,write_csv,write_json
from experiments.hard import make_cases, milp_reference, search, greedy, valid, optimistic
from experiments.pacti_model import all_checks
from lifecycle.chain import TASKS,context,proof_service
from fractions import Fraction as F

BUDGETS=(0.01,0.05,0.1)
POLICIES=('impact','exact','screened','anytime')

def hard_matched():
    rows=[]
    for c in make_cases():
        ref=milp_reference(c)
        if ref['status']=='censored':raise AssertionError(f'MILP failed to solve {c["id"]}')
        for budget in BUDGETS:
            for policy in POLICIES:
                if policy=='impact':
                    t=perf_counter();choose=greedy(c);elapsed=perf_counter()-t
                    x={'status':'complete' if choose else 'proved_infeasible_by_optimistic_screen',
                       'best_cost':round(sum(c['costs'][j] for j in choose),4) if choose else None,
                       'ids':choose or [],'wall_s':elapsed,'complete':True,'nodes':None}
                    if elapsed>budget:x['status']='budget_exceeded';x['complete']=False
                else:x=search(c,budget,policy)
                if x['ids'] and not valid(c,x['ids']):raise AssertionError('incomplete claimed feasible cover')
                if ref['status']=='optimal' and x['best_cost'] is not None and x['best_cost']+1e-5<ref['cost']:
                    raise AssertionError('reported incumbent less than MILP global minimum')
                rows.append({'case_id':c['id'],'family':c['family'],'n_actions':c['n_actions'],
                    'n_goals':c['n_goals'],'matched_budget_s':budget,'policy':policy,
                    'ref_status':ref['status'],'ref_cost':ref['cost'],
                    'best_feasible_cost':x['best_cost'], 'solution_found':x['best_cost'] is not None,
                    'gap_to_optimum':round((x['best_cost']/ref['cost']-1),6) if ref['status']=='optimal' and x['best_cost'] is not None else None,
                    'censored':not x['complete'], 'algorithm_status':x['status'],
                    'wall_s':x['wall_s'], 'strict_wall_budget_overrun':x['wall_s']>budget,
                    'search_nodes':x['nodes'], 'claim_qualification_attempted':False,
                    'interpretation':'hypothetical plan only, no acceptance proof'})
    return rows


def aggregate_matched(rows):
    out=[]
    for budget in BUDGETS:
        for policy in POLICIES:
            rs=[r for r in rows if r['matched_budget_s']==budget and r['policy']==policy]
            assert len(rs)==10
            gaps=[r['gap_to_optimum'] for r in rs if r['gap_to_optimum'] is not None]
            out.append({'budget_s':budget,'policy':policy,'n_underlying_hard_instances':len(rs),
                 'found_feasible':sum(r['solution_found'] for r in rs),
                 'censored':sum(r['censored'] for r in rs),
                 'wall_budget_overrun':sum(r['strict_wall_budget_overrun'] for r in rs),
                 'matched_ref_infeasible':sum(r['ref_status']=='infeasible' for r in rs),
                 'median_gap_feasible_instances':round(median(gaps),6) if gaps else None,
                 'mean_gap_feasible_instances':round(mean(gaps),6) if gaps else None,
                 'max_gap_feasible_instances':round(max(gaps),6) if gaps else None,
                 'n_gaps_observed':len(gaps),
                 'no_gap_not_zero':'Missing feasible solutions excluded from gap, counted separately'})
    return out


def per_case_cost(rows):
    out=[];lookup=defaultdict(dict)
    for row in rows:
        lookup[(row['cohort'],row['case_id'])][row['policy']]=row
    for (cohort,cid),g in sorted(lookup.items()):
        if not {'impact_screened','exact_joint','joint_screened','joint_anytime'}<=set(g):
            raise AssertionError(f'incomplete policy comparison {cid}')
        b=g['impact_screened']
        for pol in ('exact_joint','joint_screened','joint_anytime'):
            r=g[pol]
            assert str(r['attainable'])==str(b['attainable'])
            out.append({'cohort':cohort,'case_id':cid,'family':r['family'],
                 'stratum':'attainable' if str(r['attainable']) in ('True','true','1') else 'unattainable',
                 'policy':pol, 'paired_cost_delta_policy_minus_impact':round(float(r['cost_units'])-float(b['cost_units']),5),
                 'paired_attempt_delta':int(r['n_attempts'])-int(b['n_attempts']),
                 'policy_stop':r['stop_reason'],'baseline_stop':b['stop_reason']})
    return out

def aggregate_family(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['cohort'],r['family'],r['stratum'],r['policy'])].append(r)
    out=[]
    for (cohort,family,stratum,policy),v in sorted(groups.items()):
        deltas=[z['paired_cost_delta_policy_minus_impact'] for z in v]
        out.append({'cohort':cohort,'family':family,'stratum':stratum,'policy':policy,
            'n_case_structures':len(v),'median_delta':round(median(deltas),4),
            'mean_delta':round(mean(deltas),4),
            'better':sum(z<0 for z in deltas),'worse':sum(z>0 for z in deltas),
            'ties':sum(z==0 for z in deltas),
            'minimum_delta':min(deltas),'maximum_delta':max(deltas)})
    return out

def backend_measurements():
    # This is actual execution of independent finite-Pacti-derived checker,
    # NOT empirical cost of arbitrary verification tasks or engineers.
    out=[];ctx=context()
    for task in TASKS:
        if task.profile!='one_step_clock_1' or task.id in ('unnecessary_task','contradictory_stop'):continue
        wall=[];cpu=[];observed=[]
        for _ in range(9):
            t=perf_counter();p=process_time();r=proof_service(task,ctx,F('1/2'))
            wall.append(perf_counter()-t);cpu.append(process_time()-p);observed.append(r['status'])
        out.append({'task_id':task.id,'source':task.source,'n_measured':9,'status':observed[-1],
          'median_wall_s':median(wall),'median_cpu_s':median(cpu),
          'min_wall_s':min(wall),'max_wall_s':max(wall)})
    return out

def run(outdir):
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    inp=ROOT/'results/C/policy_all_cohorts.csv'
    with inp.open(newline='') as f:original=list(csv.DictReader(f))
    assert len(original)==1248
    paired=per_case_cost(original)
    fam=aggregate_family(paired)
    hard=hard_matched()
    matched=aggregate_matched(hard)
    measured=backend_measurements()
    write_csv(out/'c_matched_budget_raw.csv',hard)
    write_csv(out/'c_matched_budget_aggregate.csv',matched)
    write_csv(out/'c_paired_costs.csv',paired)
    write_csv(out/'c_family_strata.csv',fam)
    write_csv(out/'c_source_derived_measured_checkers.csv',measured)
    write_json(out/'c_review_summary.json',{
        'underlying_hard_instances':len(make_cases()),
        'budgets_same_for_all_policies':BUDGETS,
        'hard_repeated_budget_rows':len(hard),
        'hard_solutions_counted_separately_from_missing':True,
        'two_distinct_constructed_cohorts':{'legacy264':264,'typed48':48},
        'policy_case_rows_from_legacy_cohorts':len(original),
        'paired_case_delta_rows':len(paired),
        'backend_measurement_count':len(measured),
    })
    return matched

if __name__ == '__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'results/C')

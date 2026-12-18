"""Non-model-specific proof-task selection stress, same cost/cover for all.

A *restricted* monotone AND-of-goals coverage language. Does NOT exercise
all of the manuscript's typed evidence semantics; sound claim qualification
is always kept separate from hypothetical portfolio feasibility.
"""
from __future__ import annotations
import random
from itertools import combinations
from time import perf_counter
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint


def make_cases():
    rng=random.Random(20261114)
    output=[]
    for n,m,family in ((16,8,'shared'),(20,10,'shared'),(24,12,'rare'),(28,12,'rare'),
                        (16,9,'infeasible'),(20,11,'infeasible'),(24,12,'shared'),(28,14,'shared'),
                        (24,18,'adversarial'),(26,20,'adversarial')):
        pools=[]
        for i in range(n):
            k=3 if family=='adversarial' else 2+(i%4)
            pools.append(set(rng.sample(range(m),min(k,m))))
        if family!='infeasible':
            for j in range(m):pools[(j*7 if family=='adversarial' else j*3)%n].add(j)
        else:
            for p in pools:p.discard(m-1)
        if family=='rare':
            for p in pools:p.discard(m-1)
            pools[-1].add(m-1)
        costs=[round(rng.uniform(1.0 if family=='adversarial' else 0.5,2.0 if family=='adversarial' else 5.0),3) for _ in range(n)]
        output.append({'id':f'hard_{family}_{n}_{m}', 'n_actions':n,'n_goals':m,
                       'family':family,'costs':costs,'covers':[sorted(s) for s in pools],
                       'predeclared_seed':20261114})
    return output


def valid(case,ids):
    achieved=set()
    for i in ids:achieved.update(case['covers'][i])
    return len(achieved)==case['n_goals']


def optimistic(case):return valid(case,range(case['n_actions']))


def milp_reference(case):
    t=perf_counter();N=case['n_actions'];m=case['n_goals']
    A=np.array([[float(j in c) for c in case['covers']] for j in range(m)])
    result=milp(c=np.array(case['costs'],dtype=float),integrality=np.ones(N),
                bounds=Bounds(np.zeros(N),np.ones(N)),
                constraints=LinearConstraint(A,np.ones(m),np.full(m,np.inf)),
                options={'time_limit':5.0,'mip_rel_gap':0.0})
    ids=([int(i) for i,z in enumerate(result.x) if z>=0.5] if result.x is not None else [])
    if result.status==0 and result.x is not None and not valid(case,ids):
        raise AssertionError('MILP returned incomplete cover')
    return {'status':'optimal' if result.status==0 else 'infeasible' if result.status==2 else 'censored',
            'cost':round(sum(case['costs'][i] for i in ids),4) if ids else None,
            'ids':ids,'wall_s':perf_counter()-t,'raw_status':int(result.status)}


def greedy(case):
    remain=set(range(case['n_goals']));chosen=[];available=set(range(case['n_actions']))
    while remain:
        options=[]
        for i in available:
            gain=len(remain & set(case['covers'][i]))
            if gain:options.append((case['costs'][i]/gain,case['costs'][i],i))
        if not options:return None
        _,_,i=min(options);chosen.append(i);available.remove(i);remain-=set(case['covers'][i])
    return chosen


def search(case,time_budget,policy):
    """Exact DFS or bounded anytime; every reported incumbent is feasible."""
    if policy not in ('exact','screened','anytime'):raise ValueError(policy)
    start=perf_counter();n=case['n_actions'];covers=[set(z) for z in case['covers']]
    allgoal=set(range(case['n_goals']))
    if policy in ('screened','anytime') and not optimistic(case):
        return {'status':'proved_infeasible_by_optimistic_screen','best_cost':None,
                'ids':[],'wall_s':perf_counter()-start,'nodes':0,'complete':True}
    # Safe anytime incumbent: feasible greedy proposal; never count as proof
    # until actual verification outcomes are acquired.
    init=greedy(case) if policy=='anytime' else None
    best_cost=sum(case['costs'][j] for j in init) if init is not None else float('inf')
    best=init
    order=sorted(range(n),key=lambda i:-(len(covers[i])/case['costs'][i]))
    suffix=[set() for _ in range(n+1)]
    for i in reversed(range(n)):suffix[i]=suffix[i+1]|covers[order[i]]
    nodes=0;cut=False
    def visit(pos,found,chosen,cost):
        nonlocal best_cost,best,nodes,cut
        if cut:return
        nodes+=1
        if nodes%32==0 and perf_counter()-start>time_budget:
            cut=True;return
        if allgoal<=found:
            if cost+1e-10<best_cost:
                best_cost=cost;best=list(chosen)
            return
        if pos>=n or cost>=best_cost or not allgoal<=found|suffix[pos]:return
        k=order[pos]
        visit(pos+1,found|covers[k],chosen+[k],cost+case['costs'][k])
        visit(pos+1,found,chosen,cost)
    visit(0,set(),[],0.)
    duration=perf_counter()-start
    if best is not None and not valid(case,best):raise AssertionError('unsound hypothetical incumbent')
    return {'status':'time_limit_censored' if cut else 'complete',
            'best_cost':round(best_cost,4) if best is not None else None,
            'ids':best or [],'wall_s':duration,'nodes':nodes,'complete':not cut}


def run_stress():
    rows=[]
    for case in make_cases():
        ref=milp_reference(case)
        for policy in ('impact','exact','screened','anytime'):
            for budget in ([0.002,0.01,0.03,0.10] if policy=='anytime' else [0.01 if case['family']=='adversarial' else 0.30]):
                if policy=='impact':
                    t=perf_counter();chosen=greedy(case);res={'status':'complete' if chosen else 'proved_infeasible_by_optimistic_screen',
                        'best_cost':sum(case['costs'][i] for i in chosen) if chosen else None,
                        'ids':chosen or [],'wall_s':perf_counter()-t,'nodes':None,'complete':True}
                else:res=search(case,budget,policy)
                if ref['status']=='optimal' and res['complete'] and res['best_cost'] is not None:
                    if res['best_cost']<ref['cost']-1e-6:raise AssertionError('beat MILP optimum impossibly')
                rows.append({'case_id':case['id'],'family':case['family'],'n_actions':case['n_actions'],
                             'n_goals':case['n_goals'],'policy':policy,'planning_budget_s':budget,
                             'reference_status':ref['status'],'reference_optimal_cost':ref['cost'],
                             'reference_wall_s':ref['wall_s'],'plan_status':res['status'],
                             'best_feasible_cost':res['best_cost'],
                             'gap_to_optimum':round(res['best_cost']/ref['cost']-1.,6) if ref['status']=='optimal' and res['best_cost'] is not None else None,
                             'planning_wall_s':res['wall_s'],'search_nodes':res['nodes'],
                             'hypothetical_only_no_claim_promotion':True})
    return make_cases(),rows

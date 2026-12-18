"""Matched policy variants with common evidence gate and optimistic screening."""
from __future__ import annotations
from heapq import heappush,heappop
from exp_a.planner import portfolios,evaluate,portfolio_compatible
from exp_c.policies import (choose as legacy_choose, globally_blocked, usable_candidates,
                            deficiency_score,action_bundle)

POLICIES=('impact_screened','exact_joint','joint_screened','joint_anytime')


def _optimistic_screen(case):
    if globally_blocked(case):
        return False,{'decision':'blocked_scope_or_assumption'}
    eligible=usable_candidates(case)
    residual=deficiency_score(case,eligible)
    if residual>1e-10:
        return False,{'decision':'optimistically_infeasible','residual':round(residual,4)}
    return True,{'decision':'optimistically_possible'}


def _select_from_portfolio(case,p):
    ids=set(p['actions'])
    options=[a for a in case['actions'] if a['id'] in ids and
             not set(a.get('requires',[]))&ids]
    if not options:return None
    return min(options,key=lambda a:(a['estimated_cost'],a['id']))['id']


def _anytime(case,max_expansions):
    """Best-first partial action search. If cutoff reached, fall back to
    impact heuristic; a candidate prefix NEVER becomes accepted evidence.
    """
    candidates=usable_candidates(case)
    lookup={a['id']:a for a in candidates}
    items=sorted(candidates,key=lambda a:a['id'])
    heap=[(0.,(),-1)]
    explored=0
    while heap and explored<max_expansions:
        cost,chosen,last=heappop(heap)
        explored+=1
        selected=[items[i] for i in chosen]
        if portfolio_compatible(selected) and evaluate(case,selected):
            p={'actions':[a['id'] for a in selected], 'estimated_cost':cost}
            first=_select_from_portfolio(case,p)
            if first:return first,{'decision':'bounded_joint_portfolio','search_expansions':explored,'portfolio':p['actions']}
        for i in range(last+1,len(items)):
            # a branch may have ineligible prerequisites; final check ensures
            # all selected actions are compatible and all prerequisites exist.
            heappush(heap,(cost+items[i]['estimated_cost'],chosen+(i,),i))
    name,base=legacy_choose(case,'impact_greedy')
    return name,{'decision':'anytime_budget_fallback', 'search_expansions':explored,
                 'fallback_decision':base['decision']}


def choose(case,policy,*,max_expansions=96):
    if policy not in POLICIES:raise ValueError(policy)
    if policy=='impact_screened':
        return legacy_choose(case,'impact_greedy')
    if policy=='exact_joint':
        return legacy_choose(case,'joint_portfolio')
    feasible,metadata=_optimistic_screen(case)
    if not feasible:return None,metadata
    if policy=='joint_anytime':return _anytime(case,max_expansions)
    plan=portfolios(case)
    for p in plan['portfolios']:
        candidate=_select_from_portfolio(case,p)
        if candidate is not None:
            return candidate,{'decision':'joint_after_common_optimistic_screen',
                              'subsets_checked':plan['evaluated_subsets'],
                              'portfolio':p['actions']}
    return None,{'decision':'no_compatible_complete_portfolio',
                 'subsets_checked':plan['evaluated_subsets']}

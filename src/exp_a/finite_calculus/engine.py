"""Proposed finite judgment checker and backward rule expansion.

Models manuscript sections III-C, IV-A/D/E/F/G, V-A/B under an explicit
small finite trace/rectangular path language. This is NOT a checker for all
external temporal/contract logics. Evidence use is individual eligibility;
whole-claim entailment is performed collectively after AND/OR derivation.
"""
from __future__ import annotations
from itertools import combinations
from time import perf_counter
from .cases import JUDGMENTS, PROOF_METHODS, MUST


def _trace_scope(case,atom):
    return [s for s in case['system_traces'] if s['scope']==atom and s['trigger_step'] is not None]


def _raw_check(case,judgment,atom,branch):
    """Finite certificate verifier; not inferred from a claimed 'proved' flag."""
    traces=_trace_scope(case,atom)
    if judgment=='N':return bool(traces)
    if judgment=='H':
        k=int(case['claim']['deadline_ms']//case['claim']['step_ms'])
        return all(t['trigger_step']<=case['claim']['horizon_steps']-k for t in traces) or case['horizon_extension_checked'] is True
    if judgment=='E':return case.get('environment_validated',False) is True
    if judgment in ('AUX_A','AUX_B','ALT_CERT'):return True  # proof is an explicit external trusted fact
    if judgment=='VCT':
        # Contract-only arithmetic and delivery correspondence: no system trace appears here.
        plan=branch['stage_bounds_ms'];itf=case['interface']
        return (sum(plan[k] for k in ('perception','controller'))+itf['interface_extra_ms']<=case['claim']['deadline_ms']
                and itf['event_correspondence'] and itf['clock_correspondence'])
    if judgment=='I12':
        if not (case['interface']['event_correspondence'] and case['interface']['clock_correspondence']
                and case['interface']['interface_extra_ms']>=0):return False
        # Actual system/contract event correspondence is separate from the
        # contract-only arithmetic proof. Absence MUST be visible here.
        for t in traces:
            if t['perception_delivered'] and t['controller_delivered']:
                expected=t['detection_ms']+t['controller_ms']+case['interface']['interface_extra_ms']
                if t['response_ms'] is None or t['response_ms']!=expected:return False
        return True
    if judgment=='K2':return all(t['arrival_gap_ms']>=case['interface']['arrival_min_gap_ms'] for t in traces)
    if judgment in ('L1','L2','T1','T2','B1','B2','D1','D2'):
        component='perception' if judgment[-1]=='1' else 'controller'
        vm=case['verification_traces'][component]
        link=case['model_links'][component]
        if judgment[0]=='L':
            if not link['signed'] or not link['preserves_absence']:return False
            for t in traces:
                v=vm.get(link['mapping'].get(t['id']))
                if v is None:return False
                if v['delivered'] != t[component+'_delivered']:return False
                if v['triggered'] != (t['trigger_step'] is not None):return False
            return True
        if judgment[0]=='T':
            for t in traces:
                v=vm.get(link['mapping'].get(t['id']))
                if v is None:return False
                delay=t['detection_ms' if component=='perception' else 'controller_ms']
                if v['delay_ms']!=delay or v['delivered']!=t[component+'_delivered']:
                    return False
                if component=='controller' and v['arrival_gap_ms']!=t['arrival_gap_ms']:return False
            return True
        entries=[vm.get(link['mapping'].get(t['id'])) for t in traces]
        if any(v is None for v in entries):return False
        if judgment[0]=='D':return all(v['delivered'] for v in entries)
        if judgment=='B1':return all(v['delay_ms']<=branch['stage_bounds_ms']['perception'] for v in entries if v['delivered'])
        if judgment=='B2':
            # Conditional guarantee for controller input-arrival assumption A2.
            return all(v['delay_ms']<=branch['stage_bounds_ms']['controller'] for v in entries
                       if v['delivered'] and v['arrival_gap_ms']>=case['interface']['arrival_min_gap_ms'])
    return False


def _admit_record(record,case,atom,branch,*,proposed=False):
    c=case['claim'];j=record['judgment']
    if j not in JUDGMENTS:return False
    if atom not in record['scope'] or record['clock']!=c['clock'] or record['interpretation']!=c['interpretation']:return False
    if record['claim_kind']!='universal_model' or record['method'] not in PROOF_METHODS:return False
    if any(c['versions'].get(k)!=v for k,v in record['versions'].items()):return False
    if proposed:
        return record['status']=='proposed' and record.get('resource') not in ('forbidden',)
    if record['status']!='proved' or not record['integrity_checked'] or not record['certificate_checked']:return False
    if record['judgment'] in ('B1','B2') and record.get('proved_bound_ms') is not None:
        component='perception' if j=='B1' else 'controller'
        if record['proved_bound_ms']>branch['stage_bounds_ms'][component]:return False
    return _raw_check(case,j,atom,branch)


def _known(case,branch,atom,actions=()):
    known=set()
    for e in case['evidence']:
        if _admit_record(e,case,atom,branch):known.add(e['judgment'])
    for a in actions:
        if _admit_record(a,case,atom,branch,proposed=True):known.add(a['judgment'])
    while True:
        new={r['conclusion'] for r in branch['aux_rules'] if set(r['premises'])<=known}
        if new<=known:return known
        known |= new


def obligation_graph(case,branch,atom):
    """Backward derive all required leaves including joint auxiliary antecedents."""
    # Eq.(18): required typed leaves are expanded from the rule schema,
    # never reduced by a caller-supplied incomplete branch manifest.
    required=set(MUST)|set(branch['required'])
    if case.get('environment_nontrivial'):required.add('E')
    k=int(case['claim']['deadline_ms']//case['claim']['step_ms'])
    if any(t['trigger_step'] is not None and t['trigger_step']>case['claim']['horizon_steps']-k
           for t in case['system_traces'] if t['scope']==atom):required.add('H')
    heads={r['conclusion']:r for r in branch['aux_rules']}
    leaves=set();edges=[];seen=set()
    def expand(p):
        if p in seen:return
        seen.add(p)
        if p in heads:
            r=heads[p]
            edges.append({'conclusion':p,'premises':list(r['premises']),'type':'joint_auxiliary'})
            for dep in r['premises']:expand(dep)
        else:leaves.add(p)
    for req in sorted(required):expand(req)
    return {'scope_atom':atom,'branch':branch['id'],'derived_leaf_types':{j:JUDGMENTS[j] for j in sorted(leaves)},
            'derived_leaves':sorted(leaves),'joint_auxiliary_edges':edges,
            'required_judgments':sorted(required)}


def _actions_compatible(case,selected):
    selected_ids={a['id'] for a in selected}
    if len(selected_ids)!=len(selected):return False
    for a in selected:
        if not set(a.get('prerequisites',[]))<=selected_ids:return False
        if set(a.get('incompatible',[])) & selected_ids:return False
    return True


def qualify(case,*,hypothetical=()):
    """Positive result is model-relative; proposed facts never enter normal acceptance."""
    if any(z['validated'] and z['violation'] and z['same_model'] and z['scope'] in case['scope_atoms']
           for z in case['model_counterexamples']):
        return {'verdict':'model_refuted','branch':None,'open_judgments':[],'consistency_alarm':True}
    if any(case['applicability'].get(a)!='SAT' for a in case['scope_atoms']):
        return {'verdict':'open','branch':None,'open_judgments':['applicability_or_nonvacuity_unresolved'],'consistency_alarm':False}
    if not _actions_compatible(case,hypothetical):
        return {'verdict':'open','branch':None,'open_judgments':['action_compatibility'],'consistency_alarm':False}
    candidates=[]
    for branch in case['branches']:
        missing=set()
        for atom in case['scope_atoms']:
            g=obligation_graph(case,branch,atom)
            known=_known(case,branch,atom,hypothetical)
            missing |= set(g['required_judgments'])-known
            missing |= set(g['derived_leaves'])-known
        if not missing:
            return {'verdict':'candidate_feasible' if hypothetical else 'model_relative_supported',
                    'branch':branch['id'],'open_judgments':[],'consistency_alarm':False}
        candidates.append((len(missing),sorted(missing)))
    missing=min(candidates,key=lambda v:(v[0],v[1]))[1] if candidates else ['no_decomposition']
    return {'verdict':'open','branch':None,'open_judgments':missing,'consistency_alarm':False}


def minimal_portfolios(case):
    """Exhaustive joint auxiliary and contract task search; cost is NOMINAL."""
    actions=case['actions'];first=[];evaluated=0;start=perf_counter()
    for n in range(len(actions)+1):
        for indices in combinations(range(len(actions)),n):
            mask=sum(1<<k for k in indices)
            if any(mask & m==m for m in first):continue
            selected=[actions[k] for k in indices]
            if not _actions_compatible(case,selected):continue
            evaluated+=1
            if qualify(case,hypothetical=selected)['verdict'] in ('candidate_feasible','model_relative_supported'):
                first.append(mask)
    portfolios=[{'actions':[a['id'] for i,a in enumerate(actions) if m & (1<<i)],
                'estimated_cost':round(sum(a['cost_units'] for i,a in enumerate(actions) if m & (1<<i)),4)}
                for m in first]
    portfolios.sort(key=lambda x:(x['estimated_cost'],x['actions']))
    return {'portfolios':portfolios,'subsets_evaluated':evaluated,'seconds':perf_counter()-start}

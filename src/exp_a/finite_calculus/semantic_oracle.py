"""Independent reference: direct finite trace/model checks and propositional SAT.

Does not import the candidate evaluator or its helper functions. A proof
certificate is checked against enumerated source/verifier traces. Auxiliary
entailment is checked by enumerating all valuations, not forward closure.
"""
from __future__ import annotations
from itertools import product,combinations


def _trusted(record,case,atom,branch,hypothetical=False):
    claim=case['claim']
    if atom not in record.get('scope',()):return False
    if record.get('clock')!=claim['clock'] or record.get('interpretation')!=claim['interpretation']:return False
    if record.get('claim_kind')!='universal_model':return False
    if record.get('method') not in ('enumeration','smt','proof_assistant'):return False
    if any(claim['versions'].get(k)!=v for k,v in record.get('versions',{}).items()):return False
    if hypothetical:return record.get('status')=='proposed' and record.get('resource')!='forbidden'
    if record.get('status')!='proved' or not record.get('integrity_checked') or not record.get('certificate_checked'):
        return False
    if record['judgment'] in ('B1','B2') and record.get('proved_bound_ms') is not None:
        which='perception' if record['judgment']=='B1' else 'controller'
        if record['proved_bound_ms']>branch['stage_bounds_ms'][which]:return False
    return _semantic_truth(case,atom,branch,record['judgment'])


def _semantic_truth(c,atom,b,j):
    events=[x for x in c['system_traces'] if x['scope']==atom and x['trigger_step'] is not None]
    if j=='N':return len(events)>0
    if j=='H':
        end=c['claim']['horizon_steps'];d=c['claim']['deadline_ms']//c['claim']['step_ms']
        return c['horizon_extension_checked'] or all(e['trigger_step']<=end-d for e in events)
    if j=='E':return c.get('environment_validated',False)
    if j in ('AUX_A','AUX_B','ALT_CERT'):return True
    if j=='VCT':
        # Enumerate extreme rectangular contract delays, WITHOUT reading system traces.
        d1=b['stage_bounds_ms']['perception'];d2=b['stage_bounds_ms']['controller'];extra=c['interface']['interface_extra_ms']
        if not (c['interface']['event_correspondence'] and c['interface']['clock_correspondence']):return False
        for x in range(int(d1)+1):
            for y in range(int(d2)+1):
                if x+y+extra>c['claim']['deadline_ms']:return False
        return True
    if j=='I12':
        if not (c['interface']['event_correspondence'] and c['interface']['clock_correspondence']
                and c['interface']['interface_extra_ms']>=0):return False
        for s in events:
            if s['perception_delivered'] and s['controller_delivered']:
                if s['response_ms'] is None:return False
                if s['response_ms']-s['detection_ms']-s['controller_ms']!=c['interface']['interface_extra_ms']:
                    return False
        return True
    if j=='K2':
        return not any(e['arrival_gap_ms']<c['interface']['arrival_min_gap_ms'] for e in events)
    comp='perception' if j.endswith('1') else 'controller'
    if j not in ('B1','B2','D1','D2','L1','L2','T1','T2'):return False
    source=c['verification_traces'][comp];link=c['model_links'][comp]
    # Independent total-map/trace-inclusion/absent-event check.
    pairs=[]
    for s in events:
        vid=link['mapping'].get(s['id'])
        if vid is None or vid not in source:return False
        pairs.append((s,source[vid]))
    if j[0]=='L':
        if not (link['signed'] and link['preserves_absence']):return False
        return all(s[comp+'_delivered']==v['delivered'] and v['triggered'] for s,v in pairs)
    if j[0]=='T':
        k='detection_ms' if comp=='perception' else 'controller_ms'
        return all(s[k]==v['delay_ms'] and s[comp+'_delivered']==v['delivered']
                   and (comp!='controller' or s['arrival_gap_ms']==v['arrival_gap_ms']) for s,v in pairs)
    if j[0]=='D':return not any(not v['delivered'] for _,v in pairs)
    if j=='B1':
        return not any(v['delivered'] and v['delay_ms']>b['stage_bounds_ms']['perception'] for _,v in pairs)
    if j=='B2':
        threshold=c['interface']['arrival_min_gap_ms']
        return not any(v['delivered'] and v['arrival_gap_ms']>=threshold and
                       v['delay_ms']>b['stage_bounds_ms']['controller'] for _,v in pairs)
    return False


def _follows(rules,facts,wanted):
    vars=sorted({wanted}|set(facts)|{p for r in rules for p in r['premises']}|{r['conclusion'] for r in rules})
    for assignment in product((False,True),repeat=len(vars)):
        valuation=dict(zip(vars,assignment))
        if any(not valuation[p] for p in facts):continue
        if any(all(valuation[p] for p in rule['premises']) and not valuation[rule['conclusion']] for rule in rules):continue
        if not valuation[wanted]:return False
    return True


def reference_verdict(case,proposed=()):
    for cx in case['model_counterexamples']:
        if cx['scope'] in case['scope_atoms'] and cx['validated'] and cx['same_model'] and cx['violation']:
            return 'model_refuted'
    if any(case['applicability'].get(a)!='SAT' for a in case['scope_atoms']):return 'open'
    ids={a['id'] for a in proposed}
    if len(ids)!=len(proposed) or any(set(x.get('prerequisites',[]))-ids or set(x.get('incompatible',[]))&ids for x in proposed):
        return 'open'
    for b in case['branches']:
        works=True
        for atom in case['scope_atoms']:
            evidence=set()
            for e in case['evidence']:
                if _trusted(e,case,atom,b):evidence.add(e['judgment'])
            for p in proposed:
                if _trusted(p,case,atom,b,hypothetical=True):evidence.add(p['judgment'])
            # Independent non-circular schema reconstruction. Missing a
            # leaf from the branch's supplied list cannot delete the rule.
            mandatory={'B1','B2','D1','D2','L1','L2','T1','T2',
                       'K2','I12','VCT','N','AUX_JOIN'} | set(b['required'])
            if case['environment_nontrivial']:mandatory.add('E')
            end=case['claim']['horizon_steps'];window=case['claim']['deadline_ms']//case['claim']['step_ms']
            late=any(t['trigger_step'] is not None and t['trigger_step']>end-window
                     for t in case['system_traces'] if t['scope']==atom)
            if late:mandatory.add('H')
            for j in mandatory:
                if j=='AUX_JOIN':
                    if not _follows(b['aux_rules'],evidence,'AUX_JOIN'):
                        works=False;break
                elif j not in evidence:
                    works=False;break
            if not works:break
        if works:return 'candidate_feasible' if proposed else 'model_relative_supported'
    return 'open'


def reference_portfolios(case):
    possible=[];acts=case['actions']
    for size in range(len(acts)+1):
        for indices in combinations(range(len(acts)),size):
            pick=[acts[i] for i in indices]
            if any(set(x['actions'])<=set(a['id'] for a in pick) for x in possible):continue
            if reference_verdict(case,proposed=pick) in ('candidate_feasible','model_relative_supported'):
                possible.append({'actions':[a['id'] for a in pick],
                                 'estimated_cost':round(sum(a['cost_units'] for a in pick),4)})
    return sorted(possible,key=lambda x:(x['estimated_cost'],x['actions']))


def reference_required_leaves(case,branch,atom):
    """Finite two-stage typed inference schema, independently encoded."""
    base={'B1','B2','D1','D2','L1','L2','T1','T2','K2','I12','VCT','N','AUX_A','AUX_B'}
    base |= {x for x in branch['required'] if x!='AUX_JOIN'}
    if case['environment_nontrivial']:base.add('E')
    k=case['claim']['deadline_ms']//case['claim']['step_ms']
    if any(t['scope']==atom and t['trigger_step'] is not None and
           t['trigger_step']>case['claim']['horizon_steps']-k for t in case['system_traces']):
        base.add('H')
    return base

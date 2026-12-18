"""Backward obligations and evidence-gated finite Horn contract calculus.

PROPOSED IMPLEMENTATION. Does not import semantic_oracle. Every branch is an
alternative, internally coherent contract decomposition, selected globally
for a scoped claim; clauses from distinct branches are not mixed. Auxiliary
joint entailment is expressed as conjunctive premises in a reviewed rule.
"""
from __future__ import annotations
from copy import deepcopy
from itertools import combinations
from time import perf_counter

METHODS = ('exhaustive_model','smt_model','proof_assistant')


def validate(case):
    required = ('id','scope_atoms','applicability','observability','versions','clock','scope_semantics','evidence','branches','actions','counterexamples')
    for k in required:
        if k not in case: raise ValueError('missing '+k)
    if not case['scope_atoms'] or len(set(case['scope_atoms']))!=len(case['scope_atoms']):
        raise ValueError('scope atoms must be nonempty and unique')
    if set(case['applicability'])!=set(case['scope_atoms']) or set(case['observability'])!=set(case['scope_atoms']):
        raise ValueError('scope coverage differs')
    if len({b['id'] for b in case['branches']})!=len(case['branches']):raise ValueError('duplicate branches')
    if not case['branches']: raise ValueError('no candidate decomposition')
    for b in case['branches']:
        assert b['target']=='system_response'
        if len({r['id'] for r in b['rules']}) != len(b['rules']):raise ValueError('duplicate rules')
        for rule in b['rules']:
            if rule['type'] not in ('joint_aux','assumption_closure','contract_composition','model_link','ordinary'):raise ValueError('unknown rule type')
            if not set(rule['scope_atoms'])<=set(case['scope_atoms']):raise ValueError('unknown rule atom')
    if len({a['id'] for a in case['actions']})!=len(case['actions']):raise ValueError('duplicate actions')
    return case


def _scope_ok(entry, case, atom, *, candidate=False):
    if atom not in entry['scope_atoms'] or entry.get('scope_semantics')!=case['scope_semantics']:
        return False
    if entry.get('clock')!=case['clock'] or entry.get('method') not in METHODS:
        return False
    if entry.get('kind')!='universal_model':return False
    if not all(case['versions'].get(k)==v for k,v in entry.get('dependencies',{}).items()):
        return False
    if candidate:
        return entry.get('status')=='available' and entry.get('method_admitted',True)
    return (entry.get('status')=='proved' and entry.get('integrity') is True and
            entry.get('certificate_checked') is True)


def _rule_ok(rule, case, atom):
    if atom not in rule['scope_atoms'] or not rule.get('reviewed',False):return False
    if rule.get('clock')!=case['clock']:return False
    if not all(case['versions'].get(k)==v for k,v in rule.get('dependencies',{}).items()):return False
    if rule['type']=='model_link' and not rule.get('covers_nonresponse',False):return False
    if rule['type']=='contract_composition' and not rule.get('assumptions_enumerated',False):return False
    return True


def _has_applicable_counterexample(case):
    for c in case['counterexamples']:
        if (c.get('validated') and c.get('violates_system_response') and
            c.get('atom') in case['scope_atoms'] and
            case['applicability'][c['atom']]=='SAT' and
            c.get('scope_semantics')==case['scope_semantics'] and
            c.get('clock')==case['clock'] and
            all(case['versions'].get(k)==v for k,v in c.get('dependencies',{}).items())):
            return True
    return False


def _facts(case, atom, extra):
    out=set()
    for e in case['evidence']:
        if _scope_ok(e,case,atom):out.add(e['proposition'])
    for a in extra:
        if _scope_ok(a,case,atom,candidate=True):out.add(a['proposition'])
    return out


def _closure(branch, case, atom, extra):
    # Standard positive Horn least fixpoint for this typed, reviewed rule set.
    known=_facts(case,atom,extra)
    progress=True
    while progress:
        progress=False
        for rule in branch['rules']:
            if (_rule_ok(rule,case,atom) and
                    all(p in known for p in rule['premises']) and
                    rule['head'] not in known):
                known.add(rule['head']);progress=True
    return known


def derive_obligations(case):
    """Backward AND/OR graph of *potential* premises, not a claim of proof.

    Proof tokens and blocked implications are distinguished. The result is not
    asserted to be inclusion-minimal across incomparable branches.
    """
    validate(case)
    output=[]
    for branch in case['branches']:
        for atom in case['scope_atoms']:
            if case['applicability'][atom]=='UNSAT':continue
            rules_by_head={}
            for r in branch['rules']:
                if _rule_ok(r,case,atom):rules_by_head.setdefault(r['head'],[]).append(r)
            known=_closure(branch,case,atom,())
            graph=[];seen=set();blocked=[]
            def expand(target,depth=0):
                if target in seen:return
                seen.add(target)
                if target in known:return
                rs=rules_by_head.get(target,[])
                if not rs:
                    all_target=[r for r in branch['rules'] if r['head']==target and atom in r['scope_atoms']]
                    if all_target:blocked.append({'target':target,'reason':'ineligible_inference_certificate'})
                    else:graph.append(target)
                    return
                for r in rs:
                    for premise in r['premises']:expand(premise,depth+1)
            expand('system_response')
            output.append({'branch':branch['id'],'atom':atom,
                           'applicability':case['applicability'][atom],
                           'observability':case['observability'][atom],
                           'unproven_leaves':sorted(graph),'blocked_rules':blocked,
                           'supported_in_branch': 'system_response' in known})
    return output


def qualify(case, extra=()):
    """Evidence-gated qualification. `extra` may only be used for planning, not acceptance."""
    validate(case)
    if _has_applicable_counterexample(case):
        return {'verdict':'refuted','chosen_branch':None,'blockers':['verified_model_counterexample']}
    if any(case['applicability'][a]=='UNKNOWN' for a in case['scope_atoms']):
        return {'verdict':'open','chosen_branch':None,'blockers':['unknown_applicability']}
    if any(case['observability'][a]!='established' for a in case['scope_atoms'] if case['applicability'][a]=='SAT'):
        return {'verdict':'open','chosen_branch':None,'blockers':['unresolved_hazard_observability']}
    if not any(case['applicability'][a]=='SAT' for a in case['scope_atoms']):
        return {'verdict':'open','chosen_branch':None,'blockers':['no_established_applicable_atom']}
    for b in case['branches']:
        if all('system_response' in _closure(b,case,atom,extra) for atom in case['scope_atoms']
               if case['applicability'][atom]=='SAT'):
            return {'verdict':'model_relative_supported' if not extra else 'candidate_feasible',
                    'chosen_branch':b['id'],'blockers':[]}
    unresolved=derive_obligations(case)
    leaves=sorted(set(x for row in unresolved for x in row['unproven_leaves']))
    blocked=sorted(set(row['reason'] for row in unresolved for row in row['blocked_rules']))
    return {'verdict':'open','chosen_branch':None,'blockers':blocked + ['unproven:'+x for x in leaves]}


def minimal_portfolios(case):
    """Enumerate candidate action sets. Actions never become acquired proofs."""
    start=perf_counter();acts=case['actions'];min_masks=[];checked=0
    for n in range(len(acts)+1):
        for pick in combinations(range(len(acts)),n):
            mask=sum(1<<i for i in pick)
            if any((mask & m)==m for m in min_masks):continue
            checked+=1
            if qualify(case,[acts[i] for i in pick])['verdict'] in ('candidate_feasible','model_relative_supported'):
                min_masks.append(mask)
    out=[{'actions':[acts[i]['id'] for i in range(len(acts)) if mask&(1<<i)],
          'estimated_cost':sum(acts[i]['estimated_cost'] for i in range(len(acts)) if mask&(1<<i))}
         for mask in min_masks]
    out.sort(key=lambda x:(x['estimated_cost'],x['actions']))
    return {'portfolios':out,'subsets_checked':checked,'planner_seconds':perf_counter()-start}


def proof(proposition,scope,*,id=None,dependencies=None,status='proved',kind='universal_model',
          integrity=True,certificate_checked=True,scope_semantics='lux-v1',clock='sim-v1',
          method='exhaustive_model',cost=1.0,method_admitted=True):
    return {'id':id or proposition,'proposition':proposition,'scope_atoms':list(scope),
            'scope_semantics':scope_semantics,'clock':clock,'dependencies':dict(dependencies or {}),
            'status':status,'kind':kind,'integrity':integrity,
            'certificate_checked':certificate_checked,'method':method,
            'estimated_cost':cost,'method_admitted':method_admitted}


def rule(id,head,premises,scope,kind,*,reviewed=True,covers_nonresponse=True,
         assumptions_enumerated=True,clock='sim-v1',dependencies=None):
    return {'id':id,'head':head,'premises':list(premises),'scope_atoms':list(scope),
            'type':kind,'reviewed':reviewed,'covers_nonresponse':covers_nonresponse,
            'assumptions_enumerated':assumptions_enumerated,'clock':clock,
            'dependencies':dict(dependencies or {})}

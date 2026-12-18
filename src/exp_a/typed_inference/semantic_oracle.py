"""Independently specified, finite propositional semantic reference.

NO imports from calculus.py. For each atom and each decomposition, enumerate
all Boolean valuations of atomic statements. A claim is entailed iff NO
valuation satisfies accepted facts + reviewed implications while falsifying
`system_response`. This is a separate model-theoretic reference from the
proposed backward expansion and Horn fixpoint implementation.

The oracle assumes the trustworthiness of accepted proof certificates and
reviewed implication statements; it does not certify real-world fidelity.
"""
from __future__ import annotations
from itertools import product, combinations
from time import perf_counter


def _given(item,c,atom,planned=False):
    if atom not in item.get('scope_atoms',[]):return False
    if item.get('scope_semantics')!=c['scope_semantics'] or item.get('clock')!=c['clock']:return False
    if item.get('kind')!='universal_model':return False
    if item.get('method') not in ('exhaustive_model','smt_model','proof_assistant'):return False
    for d,v in item.get('dependencies',{}).items():
        if c['versions'].get(d)!=v:return False
    if planned:
        return item.get('status')=='available' and item.get('method_admitted',True)
    return item.get('status')=='proved' and item.get('certificate_checked') is True and item.get('integrity') is True


def _axiom(r,c,atom):
    if not r.get('reviewed') or atom not in r.get('scope_atoms',[]):return False
    if r.get('clock')!=c['clock']:return False
    for d,v in r.get('dependencies',{}).items():
        if c['versions'].get(d)!=v:return False
    if r.get('type')=='model_link' and not r.get('covers_nonresponse'):return False
    if r.get('type')=='contract_composition' and not r.get('assumptions_enumerated'):return False
    return True


def _countermodel_exists(facts,axioms,target='system_response'):
    """Truth-table search over material implications, not graph reachability."""
    names=sorted(set(facts)|{target}|{r['head'] for r in axioms}|
                 {p for r in axioms for p in r['premises']})
    if len(names)>16:raise ValueError('semantic oracle bounded to 16 Boolean propositions')
    idx={name:i for i,name in enumerate(names)}
    factmask=sum(1<<idx[name] for name in facts)
    premise_head=[(sum(1<<idx[p] for p in r['premises']),1<<idx[r['head']]) for r in axioms]
    goalbit=1<<idx[target]
    # Enumerate valuations compatible with evidence, checking all models.
    for flags in product((0,1),repeat=len(names)):
        val=sum(bit<<i for i,bit in enumerate(flags))
        if val&factmask!=factmask:continue
        if val&goalbit:continue
        if all((val&pre)!=pre or val&head for pre,head in premise_head):
            return True
    return False


def _refuted(c):
    for witness in c.get('counterexamples',[]):
        if not (witness.get('validated') and witness.get('violates_system_response')):continue
        atom=witness.get('atom')
        if atom not in c['scope_atoms'] or c['applicability'][atom]!='SAT':continue
        if witness.get('scope_semantics')!=c['scope_semantics'] or witness.get('clock')!=c['clock']:continue
        if all(c['versions'].get(k)==v for k,v in witness.get('dependencies',{}).items()):return True
    return False


def semantic_verdict(case,actions=()):
    """All-cell entailment requires one globally consistent decomposition."""
    if _refuted(case):return 'refuted'
    cells=case['scope_atoms']
    if any(case['applicability'][s]=='UNKNOWN' for s in cells):return 'open'
    if any(case['observability'][s]!='established' for s in cells if case['applicability'][s]=='SAT'):return 'open'
    active=[s for s in cells if case['applicability'][s]=='SAT']
    if not active:return 'open'
    for branch in case['branches']:
        all_entail=True
        for atom in active:
            facts={r['proposition'] for r in case['evidence'] if _given(r,case,atom)}
            facts|={a['proposition'] for a in actions if _given(a,case,atom,planned=True)}
            axioms=[r for r in branch['rules'] if _axiom(r,case,atom)]
            if _countermodel_exists(facts,axioms):
                all_entail=False;break
        if all_entail:
            return 'candidate_feasible' if actions else 'model_relative_supported'
    return 'open'


def reference_portfolios(case):
    """Truth-table semantic oracle, then independent all-subset minimality."""
    start=perf_counter();acts=case['actions']
    if len(acts)>12:raise ValueError('reference action catalog >12')
    viable=[]
    for n in range(len(acts)+1):
        for subset in combinations(range(len(acts)),n):
            if semantic_verdict(case,[acts[i] for i in subset]) in ('candidate_feasible','model_relative_supported'):
                viable.append(frozenset(subset))
    minimum=[s for s in viable if not any(t<s for t in viable)]
    output=[{'actions':[acts[i]['id'] for i in range(len(acts)) if i in s],
             'estimated_cost':sum(acts[i]['estimated_cost'] for i in s)} for s in minimum]
    return {'portfolios':sorted(output,key=lambda x:(x['estimated_cost'],x['actions'])),
            'reference_seconds':perf_counter()-start,'subsets_checked':2**len(acts)}

"""Censored timing study across catalogs, scope atoms, depth and shared tasks."""
from __future__ import annotations
from copy import deepcopy
from multiprocessing import Process, Queue
from time import perf_counter
from .cases import base
from .calculus import minimal_portfolios,proof,rule
from .semantic_oracle import semantic_verdict


def scenario(actions=8,scope_atoms=1,requirements=2,depth=2,shared=1,subrequirements=1):
    c=base();c['id']=f'scaling_a{actions}_s{scope_atoms}_r{requirements}_d{depth}_shared{shared}'
    atoms=[f's{i}' for i in range(scope_atoms)];c['scope_atoms']=atoms
    c['applicability']={a:'SAT' for a in atoms};c['observability']={a:'established' for a in atoms}
    if requirements>actions:raise ValueError('required proofs exceed action catalog')
    c['evidence']=[proof(p,atoms) for p in ('delivery','assumption_closed','model_fidelity')]
    c['actions']=[proof(f'aux_{i}',atoms,id=f'a{i}',status='available',cost=1.0) for i in range(actions)]
    if subrequirements>requirements:raise ValueError('more independent subrequirements than required action proofs')
    shared_count=min(max(0,shared-1), max(0,requirements-subrequirements))
    common=[f'aux_{i}' for i in range(shared_count)]
    groups=[list(common) for _ in range(subrequirements)]
    for idx in range(shared_count,requirements):groups[(idx-shared_count)%subrequirements].append(f'aux_{idx}')
    rs=[rule(f'requirement_{j}',f'requirement_{j}',grp,atoms,'joint_aux') for j,grp in enumerate(groups)]
    rs.append(rule('all_requirements','joint_0',[f'requirement_{j}' for j in range(subrequirements)],atoms,'ordinary'))
    prev='joint_0'
    for d in range(max(0,depth-1)):
        head=f'layer_{d}'
        rs.append(rule(f'chain_{d}',head,[prev],atoms,'ordinary'))
        prev=head
    rs.append(rule('compose','composed_response',[prev,'delivery','assumption_closed'],atoms,'contract_composition'))
    rs.append(rule('link','system_response',['composed_response','model_fidelity'],atoms,'model_link'))
    c['branches']=[{'id':'J1','target':'system_response','rules':rs}]
    return c


def _worker(q,c):
    try:
        t=perf_counter();res=minimal_portfolios(c)
        q.put({'status':'completed','planner_seconds':perf_counter()-t,
               'n_portfolios':len(res['portfolios']),'subsets_checked':res['subsets_checked']})
    except BaseException as e:q.put({'status':'error','error':repr(e)})


def measure(c,limit_s=1.25):
    q=Queue();p=Process(target=_worker,args=(q,c));p.start();p.join(limit_s)
    if p.is_alive():p.terminate();p.join();result={'status':'timeout_censored','planner_seconds':None,'right_censored_at_s':limit_s}
    else:result=q.get() if not q.empty() else {'status':'error','error':'worker produced no output'}
    # Separate backend-reference cost: evaluate only status of the initial state,
    # not the 2**n entire oracle portfolio search (different workload).
    t=perf_counter()
    try:
        result['reference_single_entailment_verdict']=semantic_verdict(c)
        result['reference_single_entailment_status']='completed'
    except ValueError as exc:
        result['reference_single_entailment_verdict']=None
        result['reference_single_entailment_status']='not_executed_domain_limit'
    result['reference_single_entailment_seconds']=perf_counter()-t
    return {**{k:c[k] for k in ('id',)},'n_actions':len(c['actions']),
            'n_scope_atoms':len(c['scope_atoms']),
            'n_rules':len(c['branches'][0]['rules']), **result}


def campaign():
    configs=[dict(actions=n,requirements=n,scope_atoms=1,depth=2,shared=1) for n in (4,6,8,10,12,14,16)]
    configs += [dict(actions=8,requirements=4,scope_atoms=s,depth=2,shared=1) for s in (1,2,4)]
    configs += [dict(actions=8,requirements=4,scope_atoms=2,depth=d,shared=1) for d in (2,4,6)]
    configs += [dict(actions=8,requirements=6,scope_atoms=2,depth=3,shared=x,subrequirements=3) for x in (1,2,4)]
    configs += [dict(actions=8,requirements=r,scope_atoms=2,depth=3,shared=2) for r in (2,4,6,8)]
    configs += [dict(actions=8,requirements=6,scope_atoms=2,depth=3,shared=2,subrequirements=n) for n in (1,2,3,4)]
    rows=[]
    for config in configs:
        c=scenario(**config);item=measure(c);item.update(n_required_auxiliary_facts=config['requirements'],n_subrequirements=config.get('subrequirements',1),graph_depth=config['depth'],shared_proof_tasks=max(0,config['shared']-1))
        rows.append(item)
    return rows

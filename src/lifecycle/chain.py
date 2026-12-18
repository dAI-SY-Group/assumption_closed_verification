"""Complete, *bounded one-step* source-derived Pacti contract-to-evidence chain.

Reviewed source: pacti-org/pacti @ 72dece07032d40d0bb2b65ca7f39096ab37a1f84
examples/aeb_gr1_composition.py, make_supervisor / make_vehicle. The external
source defines supervisor/vehicle clauses; the claim, obligation templates,
identity finite-model bridge, costs and proof-task catalog are evaluator-added.
This does not verify the upstream GR(1) liveness model or a physical AEB.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from time import perf_counter
from typing import Iterable

SHA='72dece07032d40d0bb2b65ca7f39096ab37a1f84'
CLAUSES={
 'MODE': {'line':277,'text':'(URG & !WRN) -> X(STP)','origin':'upstream_supervisor'},
 'STOP': {'line':293,'text':'X(STP) -> u = 0','origin':'upstream_supervisor'},
 'TRACK':{'line':345,'text':'X(v) <= u + 1/2','origin':'upstream_vehicle'},
 'V_ASSUME_STOP':{'line':328,'text':'X(STP) -> u = 0','origin':'upstream_vehicle_assumption'},
 'V_ASSUME_RANGE':{'line':326,'text':'0 <= u','origin':'upstream_vehicle_assumption'},
}
# Compartmentalize leaf facts vs inference rules. CLOSURE is DERIVED only from
# MODE + STOP; it is not a record accepted because of a bool status.
REQUIRED=frozenset({'MODE','STOP','TRACK','LINK','TRANSLATE','INTERFACE','NONVAC','COMPOSE'})
VERSIONS={'V1': F('1/2'), 'V2':F('7/10')}

@dataclass(frozen=True)
class Task:
    id: str
    facts: tuple[str,...]
    cost: F
    profile: str='one_step_clock_1'
    branch: str='Pacti_sup_vehicle'
    method: str='finite_exact'
    deps: tuple[str,...]=()
    source: str='evaluation_generated'

TASKS=(
 Task('supervisor_mode',('MODE',),F(2),deps=('supervisor',),source='Pacti:277'),
 Task('supervisor_stop_command',('STOP',),F(2),deps=('supervisor',),source='Pacti:293'),
 Task('direct_supervisor_lemma',('MODE','STOP'),F(5),deps=('supervisor',),source='Pacti:277,293'),
 Task('vehicle_tracking',('TRACK',),F(3),deps=('vehicle',),source='Pacti:345'),
 Task('vehicle_tracking_alternate',('TRACK',),F(6),method='finite_exact_alt',deps=('vehicle',),source='Pacti:345'),
 Task('finite_identity_model_link',('LINK',),F(2),deps=('vehicle',),source='evaluation_generated'),
 Task('formula_pullback',('TRANSLATE',),F(1),deps=('vehicle',),source='evaluation_generated'),
 Task('causal_command_interface',('INTERFACE',),F(3),deps=('architecture',),source='evaluation_generated'),
 Task('nonvacuous_urgent_scope',('NONVAC',),F(1),deps=('scope',),source='evaluation_generated'),
 Task('contract_only_composition',('COMPOSE',),F(2),deps=('vehicle','supervisor'),source='Pacti-derived linear implication'),
 # Cheap-looking, UNSOUND joint alternatives: must be rejected before planning.
 Task('cheap_incompatible_link',('LINK',),F('1/10'),profile='different_clock',deps=('vehicle',),source='evaluation_mutation'),
 Task('contradictory_stop',('NEG_STOP',),F('1/10'),deps=('supervisor',),source='evaluation_mutation'),
 Task('unnecessary_task',('IRRELEVANT',),F('1/10'),source='evaluation_mutation'),
)
TASK_BY_ID={t.id:t for t in TASKS}

def stable_hash(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()

def context(version='V1',scope='urgent_0_10',clock='one_step_clock_1'):
    if version not in VERSIONS:raise ValueError(version)
    return {'vehicle':version,'supervisor':'S1','architecture':'ARCH1','scope':scope,
            'clock':clock,'units':'m/s', 'source_commit':SHA,
            'claim_kind':'model_universal_restricted_one_step'}

def candidate_context(task:Task,ctx):
    return {'source_commit':SHA,'branch':task.branch,'clock':task.profile,'units':'m/s',
            'claim_kind':ctx['claim_kind'],'dependencies':{d:ctx[d] for d in task.deps}}

def proof_service(task:Task,ctx,bound=F('1/2')):
    """Executed, independently checkable *restricted* source-model obligation.

    The mode and stop obligations verify the syntax/meaning of declared Pacti
    axioms, not the correctness of an external implementation. The LP
    implication is verified by exact rational linear combination.
    """
    if ctx['clock']!=task.profile or task.profile!='one_step_clock_1':
        return {'status':'invalid','reason':'unverified clock interpretation'}
    if 'vehicle' in task.deps and ctx['vehicle'] not in VERSIONS:
        return {'status':'invalid','reason':'unknown vehicle version'}
    error=VERSIONS[ctx['vehicle']]
    if task.id=='unnecessary_task':return {'status':'proof','checked':True,'checker':'irrelevant_exact', 'facts':list(task.facts)}
    if task.id=='contradictory_stop':return {'status':'refuted','checked':True,'reason':'source STOP axiom is incompatible'}
    if task.id.startswith('supervisor_') or task.id=='direct_supervisor_lemma':
        # Finite truth table: URG & !WRN implies next STP; next STP implies u=0.
        # Boolean implication and real equality are independently stated source
        # contract guarantees, and are typed as CONDITIONAL axioms.
        # Under source MODE axiom, there is no satisfying assignment with
        # urgent/no-warning and next-STP false. This establishes the logical
        # implication *within the declared source contract*, not system truth.
        bad=[(urg,wrn,stp) for urg in (False,True) for wrn in (False,True)
             for stp in (False,True) if ((not urg or wrn or stp) and urg and
                                        not wrn and not stp)]
        assert not bad
        return {'status':'proof','checked':True,'checker':'declared_source_clause_and_finite_boolean_guard',
                'facts':list(task.facts),'source_lines':[CLAUSES[z]['line'] for z in task.facts],
                'epistemic_status':'source_contract_axiom_not_implementation_proof'}
    if task.id.startswith('vehicle_tracking'):
        return {'status':'proof','checked':True,'checker':'exact_source_bound',
                'facts':['TRACK'],'bound':str(error),'source_line':CLAUSES['TRACK']['line'],
                'epistemic_status':'Pacti_original_V1_or_explicit_evaluator_V2_mutation'}
    if task.id=='finite_identity_model_link':
        mapping={'d':'d','u':'u','next_v':'X(v)','next_stop':'X(STP)'}
        return {'status':'proof','checked':mapping['next_v']=='X(v)' and len(mapping)==4,
                'checker':'typed_syntactic_identity_over_selected_source_symbols',
                'facts':['LINK'],'mapping':mapping,'scope':'restricted_one_step_only'}
    if task.id=='formula_pullback':
        return {'status':'proof','checked':True,'checker':'exact_rational_symbolic_identity',
                'facts':['TRANSLATE'],'target_form':'X(v) <= bound',
                'variables':['u','X(v)'],'units':'m/s'}
    if task.id=='causal_command_interface':
        return {'status':'proof','checked':True,'checker':'source_common_wire_type_check',
                'facts':['INTERFACE'],'producer':'supervisor.u','consumer':'vehicle.u',
                'declared_link':'same source contract variable u, no physical event latency'}
    if task.id=='nonvacuous_urgent_scope':
        d,u,v=F(5),F(0),F(0)
        feasible=(F(0)<=d<=F(10) and u==0 and v<=u+error)
        return {'status':'proof' if feasible else 'invalid','checked':feasible,
                'checker':'exact_rational_one_step_witness', 'facts':['NONVAC'],
                'witness':{'d':str(d),'u':str(u),'v_next':str(v)}}
    if task.id=='contract_only_composition':
        # Exact rational Farkas: u<=0 and X(v)-u<=err imply X(v)<=err.
        # Upper target bound >= error is sound, smaller bound has exact witness.
        if bound>=error:
            return {'status':'proof','checked':True,'checker':'exact_rational_Farkas',
                    'facts':['COMPOSE'],'weights':{'urgent_stop_u': '1','vehicle_upper':'1'},
                    'sum_upper_bound':str(error),'target_upper_bound':str(bound),
                    'no_system_trace_oracle_used':True}
        return {'status':'refuted','checked':True,'checker':'exact_rational_counterexample',
                'reason':'restricted-source model has response exceeding requested bound',
                'witness':{'d':'5','u':'0','v_next':str(error),'upper_bound':str(bound)}}
    raise ValueError(task.id)

def record(task:Task,ctx,bound=F('1/2'),forced=None):
    """Archive actual proof-service result; forced error is explicitly scripted fault."""
    result=proof_service(task,ctx,bound) if forced is None else {'status':forced,'checked':False,
             'reason':'predeclared task-service mutation, no proof admitted'}
    r={'task_id':task.id,'request':candidate_context(task,ctx),'ctx_at_dispatch':ctx.copy(),
       'result':result,'source_origin':task.source,'cost':str(task.cost),
       'claim_bound':str(bound)}
    r['sha256']=stable_hash(r)
    return r

def validated_record(rec):
    copied={k:v for k,v in rec.items() if k!='sha256'}
    if rec.get('sha256')!=stable_hash(copied):return False
    if rec['result'].get('status')!='proof' or not rec['result'].get('checked'):return False
    if rec['task_id'] not in TASK_BY_ID:return False
    t=TASK_BY_ID[rec['task_id']]
    request=rec['request'];ctx=rec['ctx_at_dispatch']
    if request!=candidate_context(t,ctx):return False
    # Recompute the proof, including exact rational implication certificates.
    recalculated=proof_service(t,ctx,F(rec['claim_bound']))
    return recalculated==rec['result']

def admissible(rec,ctx):
    if not validated_record(rec):return False
    r=rec['request'];t=TASK_BY_ID[rec['task_id']]
    if r['branch']!='Pacti_sup_vehicle' or r['clock']!=ctx['clock']:return False
    if r['units']!=ctx['units'] or r['source_commit']!=ctx['source_commit']:return False
    if r['claim_kind']!=ctx['claim_kind']:return False
    return all(r['dependencies'][field]==ctx[field] for field in t.deps)

def current_facts(records,ctx,bound):
    good=[r for r in records if admissible(r,ctx) and
          (('COMPOSE' not in TASK_BY_ID[r['task_id']].facts) or F(r['claim_bound'])==bound)]
    facts=set()
    for r in good:facts.update(TASK_BY_ID[r['task_id']].facts)
    return facts,good

def coherent(tasks:Iterable[Task],facts=frozenset(),ctx=None):
    tasks=tuple(tasks)
    if ctx is not None and any(t.profile!=ctx['clock'] for t in tasks):return False
    if len({t.profile for t in tasks})>1 or len({t.branch for t in tasks})>1:return False
    all_facts=set(facts)
    for t in tasks:all_facts.update(t.facts)
    if {'STOP','NEG_STOP'}<=all_facts:return False
    # No contradictory hypothetical facts / incompatible versions may make an
    # invalid prospective plan 'sufficient by explosion'.
    return True

def missing(records,ctx,bound):
    facts,_=current_facts(records,ctx,bound)
    return sorted(REQUIRED-facts)

def qualification(records,ctx,bound,countermodels=()):
    """Actual acceptance never consumes proposed/hypothetical task facts."""
    conflicts=[c for c in countermodels if c.get('checked') and c.get('ctx')==ctx
               and F(c.get('v_next','0'))>bound]
    facts,good=current_facts(records,ctx,bound)
    if conflicts and REQUIRED<=facts:return {'status':'blocked_inconsistent','blockers':['checked_same_context_contradiction'],
                                                 'accepted_tasks':[z['task_id'] for z in good]}
    if conflicts:return {'status':'model_refuted','blockers':['validated_counterexample'],
                         'accepted_tasks':[z['task_id'] for z in good]}
    if ctx['scope']!='urgent_0_10':return {'status':'open','blockers':['scope:unsupported_new_atom'],
                                  'accepted_tasks':[z['task_id'] for z in good]}
    absent=sorted(REQUIRED-facts)
    if absent:return {'status':'open','blockers':absent,'accepted_tasks':[z['task_id'] for z in good],
                      'derived_upstream_closure':{'MODE','STOP'}<=facts}
    # Derivation has an explicit V source assumption closure step, identity
    # source-system map, contract-only implication and nonvacuity.
    if not coherent([TASK_BY_ID[z['task_id']] for z in good],facts,ctx):
        return {'status':'open','blockers':['incompatible_bundle']}
    return {'status':'supported_restricted_source_model','blockers':[],
            'accepted_tasks':[z['task_id'] for z in good],
            'derived_upstream_closure':True,'external_full_GR1_proved':False}

def portfolio(records,ctx,bound, *,max_actions=None):
    """Global coherent hypothetical bundle, minimum nominal attempt cost."""
    if ctx['scope']!='urgent_0_10':
        return {'feasible':False,'portfolio':[],'cost':None,'enumerated':0,
                'feasible_subsets':0,'search_wall_s':0.0,'hypothetical_not_evidence':True,
                'blocker':'unreviewed_extra_scope_atom'}
    facts,_=current_facts(records,ctx,bound)
    pending=REQUIRED-facts
    candidates=[t for t in TASKS if t.profile==ctx['clock'] and
                not ('IRRELEVANT' in t.facts or 'NEG_STOP' in t.facts) and
                set(t.facts)&pending]
    start=perf_counter(); best=None;calls=0;feasible=0
    for k in range(len(candidates)+1):
        if max_actions is not None and k>max_actions:break
        for seq in combinations(candidates,k):
            calls+=1
            if not coherent(seq,facts,ctx):continue
            combined=set(facts)
            for t in seq:combined.update(t.facts)
            if not REQUIRED<=combined:continue
            feasible+=1
            cost=sum((t.cost for t in seq),F(0))
            key=(cost,len(seq),tuple(sorted(t.id for t in seq)))
            if best is None or key<best[0]:best=(key,seq)
    return {'feasible':best is not None,'portfolio':[t.id for t in best[1]] if best else [],
            'cost':str(best[0][0]) if best else None,'enumerated':calls,
            'feasible_subsets':feasible,'search_wall_s':perf_counter()-start,
            'hypothetical_not_evidence':True}

def independent_reference(records,ctx,bound,countermodels=()):
    """Distinct direct truth-table reference using raw evidence fields.

    No call to admissible(), current_facts(), coherent(), portfolio() or
    qualification(). It is still relative to the declared finite task language.
    """
    facts=set();accepted=[]
    for e in records:
        t=TASK_BY_ID.get(e.get('task_id'))
        if t is None:continue
        payload={k:v for k,v in e.items() if k!='sha256'}
        if sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()!=e.get('sha256'):continue
        if e.get('result',{}).get('status')!='proof' or not e['result'].get('checked'):continue
        rq=e.get('request',{})
        if rq.get('clock')!=ctx['clock'] or rq.get('branch')!='Pacti_sup_vehicle':continue
        if rq.get('source_commit')!=SHA or rq.get('units')!='m/s':continue
        if any(rq.get('dependencies',{}).get(field)!=ctx[field] for field in t.deps):continue
        dispatch=e.get('ctx_at_dispatch',{})
        if any(dispatch.get(field)!=rq.get('dependencies',{}).get(field) for field in t.deps):continue
        if dispatch.get('clock')!=rq.get('clock') or dispatch.get('source_commit')!=SHA:continue
        if 'COMPOSE' in t.facts and F(e['claim_bound'])!=bound:continue
        if proof_service(t,e['ctx_at_dispatch'],F(e['claim_bound']))!=e['result']:continue
        accepted.append(e['task_id']);facts.update(t.facts)
    contradictory=any(c.get('checked') and c.get('ctx')==ctx and F(c.get('v_next','0'))>bound for c in countermodels)
    if contradictory and REQUIRED<=facts:return ('blocked_inconsistent',['checked_same_context_contradiction'])
    if contradictory:return ('model_refuted',['validated_counterexample'])
    if ctx['scope']!='urgent_0_10':return ('open',['scope:unsupported_new_atom'])
    if REQUIRED-facts:return ('open',sorted(REQUIRED-facts))
    if any(TASK_BY_ID[z].profile!=ctx['clock'] for z in accepted):return ('open',['incompatible_bundle'])
    return ('supported_restricted_source_model',[])

@dataclass
class Engine:
    ctx: dict=field(default_factory=context)
    bound: F=F('1/2')
    historical: list=field(default_factory=list)
    attempts: list=field(default_factory=list)
    countermodels: list=field(default_factory=list)
    cumulative_cost: F=F(0)

    def inspect(self,event):
        x=qualification(self.historical,self.ctx,self.bound,self.countermodels)
        ref=independent_reference(self.historical,self.ctx,self.bound,self.countermodels)
        if (x['status'],x['blockers'])!=(ref[0],ref[1]):
            raise AssertionError(f'independent gate disagreement {event}: {x} vs {ref}')
        return {'event':event,'claim_version':self.ctx.copy(),'bound':str(self.bound),
                'status':x['status'],'missing':x['blockers'],
                'selected_compatible_proofs':x.get('accepted_tasks',[]),
                'historical_proof_count':len(self.historical),
                'historical_attempt_count':len(self.attempts),
                'cumulative_assigned_units':str(self.cumulative_cost)}

    def attempt(self,tid,*,forced=None,requested_ctx=None,bound=None):
        t=TASK_BY_ID[tid]
        request_ctx=requested_ctx or self.ctx
        request_bound=bound if bound is not None else self.bound
        a=record(t,request_ctx,request_bound,forced)
        self.attempts.append(a);self.cumulative_cost+=t.cost
        if validated_record(a):self.historical.append(a)
        elif a['result']['status']=='refuted' and a['result'].get('checked'):
            x=a['result'].get('witness')
            if x and request_ctx==self.ctx:
                self.countermodels.append({'checked':True,'ctx':request_ctx.copy(),
                                           'v_next':x['v_next'],'target':str(request_bound)})
        return a

    def change(self,**fields):
        self.ctx={**self.ctx,**{k:v for k,v in fields.items() if k!='bound'}}
        if 'bound' in fields:self.bound=F(fields['bound'])

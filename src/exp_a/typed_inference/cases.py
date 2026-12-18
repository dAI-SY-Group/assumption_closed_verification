"""Predeclared expert-review feature cases and deterministic semantic mutations.
Constructed cases are **not** samples of engineering prevalence.
"""
from __future__ import annotations
from copy import deepcopy
import random
from .calculus import rule,proof


def base():
    scope=['day']
    return {'id':'BASE','family':'complete_contract', 'scope_atoms':scope,
            'applicability':{'day':'SAT'},'observability':{'day':'established'},
            'versions':{'perception':'p1','controller':'c1','arrival':'a1'},
            'clock':'sim-v1','scope_semantics':'lux-v1',
            'evidence':[proof(x,scope) for x in ('aux_detection','aux_control','delivery','assumption_closed','model_fidelity')],
            'branches':[{'id':'J1','target':'system_response','rules':[
                rule('joint','joint_timing',['aux_detection','aux_control'],scope,'joint_aux'),
                rule('compose','composed_response',['joint_timing','delivery','assumption_closed'],scope,'contract_composition'),
                rule('link','system_response',['composed_response','model_fidelity'],scope,'model_link')]}],
            'actions':[],'counterexamples':[]}


def _add_action(c, prop,scope=None,ident=None,cost=1.0):
    a=proof(prop,scope or c['scope_atoms'],id=ident or ('attempt_'+prop),status='available',cost=cost)
    c['actions'].append(a)
    return a


def _remove(c,prop):
    c['evidence']=[e for e in c['evidence'] if e['proposition']!=prop]


def curate():
    rows=[]
    def add(label,family,c,expected):
        c['id']=label;c['family']=family;c['declared_expected_verdict']=expected
        rows.append(c)
    add('T00','complete_contract',base(),'model_relative_supported')
    c=base();_remove(c,'aux_detection');_remove(c,'aux_control');_add_action(c,'aux_detection');_add_action(c,'aux_control');add('T01','joint_auxiliary',c,'open')
    c=base();_remove(c,'assumption_closed');add('T02','missing_assumption_closure',c,'open')
    c=base();_remove(c,'model_fidelity');add('T03','missing_model_link_certificate',c,'open')
    c=base();c['branches'][0]['rules'][2]['covers_nonresponse']=False;add('T04','model_link_ignores_nonresponse',c,'open')
    c=base();c['scope_atoms']=['day','night'];c['applicability']['night']='SAT';c['observability']['night']='established'
    for r in c['branches'][0]['rules']:r['scope_atoms']=['day','night']
    c['evidence']=[proof(x,['day']) for x in ('aux_detection','aux_control','delivery','assumption_closed','model_fidelity')]
    c['evidence'] += [proof(x,['night'],id='night_'+x) for x in ('aux_detection','aux_control','delivery','assumption_closed','model_fidelity')]
    add('T05','disjoint_scope_union',c,'model_relative_supported')
    c=deepcopy(c);c['evidence']=[x for x in c['evidence'] if x['id']!='night_delivery'];add('T06','partial_scope_expansion',c,'open')
    c=base();c['versions']['perception']='p2';c['evidence'][0]['dependencies']={'perception':'p1'};add('T07','historical_version_mismatch',c,'open')
    c=base();c['branches'].append({'id':'J2','target':'system_response','rules':[
        rule('alternative_1','joint_timing',['aux_detection','other_aux'],['day'],'joint_aux'),
        rule('alternative_2','composed_response',['joint_timing','delivery','assumption_closed'],['day'],'contract_composition'),
        rule('alternative_3','system_response',['composed_response','model_fidelity'],['day'],'model_link')]})
    # J1 is complete; J2 intentionally missing other_aux.
    add('T08','alternative_decompositions',c,'model_relative_supported')
    c=base();c['observability']['day']='unknown';add('T09','late_trigger_unresolved',c,'open')
    c=base();c['evidence'][0]['status']='inconclusive';add('T10','inconclusive_proof',c,'open')
    c=base();c['evidence'][0]['integrity']=False;add('T11','invalid_artifact',c,'open')
    c=base();c['evidence'][0]['kind']='finite_test';add('T12','finite_test_not_universal',c,'open')
    c=base();c['evidence'][0]['clock']='wall-v2';add('T13','clock_semantics_mismatch',c,'open')
    c=base();c['counterexamples']=[{'validated':True,'violates_system_response':True,
      'atom':'day','scope_semantics':'lux-v1','clock':'sim-v1','dependencies':{'perception':'p1'}}];add('T14','verified_counterexample',c,'refuted')
    c=base();c['applicability']['day']='UNKNOWN';add('T15','unknown_applicability',c,'open')
    c=base();c['branches'][0]['rules'][1]['assumptions_enumerated']=False;add('T16','contract_only_missing_assumptions',c,'open')
    c=base();c['evidence'][0]['certificate_checked']=False;add('T17','unchecked_certificate',c,'open')
    c=base();c['evidence'][0]['scope_semantics']='camera_raw_v2';add('T18','incompatible_measurement_meaning',c,'open')
    c=base();c['evidence'][0]['dependencies']={'arrival':'a2'};add('T19','arrival_assumption_change',c,'open')
    return rows


def generated(seed=43117,repetitions=5):
    rng=random.Random(seed)
    foundation=curate()
    rows=[]
    for rep in range(repetitions):
        order=list(range(len(foundation)));rng.shuffle(order)
        for idx in order:
            item=deepcopy(foundation[idx]);item['id']=f'G{rep:02d}_{idx:02d}'
            # Semantics-preserving, non-prevalence-sampling renaming; ensures
            # all object IDs and alternate scope labels are handled.
            alt=f'cell-{rep}-{idx}'
            for key in ('scope_atoms',):item[key]=[alt if x=='day' else x for x in item[key]]
            item['applicability']={alt if k=='day' else k:v for k,v in item['applicability'].items()}
            item['observability']={alt if k=='day' else k:v for k,v in item['observability'].items()}
            for proof_record in item['evidence']+item['actions']:
                proof_record['scope_atoms']=[alt if x=='day' else x for x in proof_record['scope_atoms']]
            for branch in item['branches']:
                for r in branch['rules']:
                    r['scope_atoms']=[alt if x=='day' else x for x in r['scope_atoms']]
            for cx in item['counterexamples']:
                if cx.get('atom')=='day':cx['atom']=alt
            # Perturb proposed costs but not truth claims.
            for a in item['actions']:a['estimated_cost']=round(a['estimated_cost']+rng.uniform(0,.7),3)
            item.pop('declared_expected_verdict',None)
            rows.append(item)
    return rows

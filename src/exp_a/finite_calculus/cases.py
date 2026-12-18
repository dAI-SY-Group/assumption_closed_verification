"""Frozen constructed cases for the complete *declared finite fragment*.

The domain is finite and uses two noncircular component contracts, explicit
verification-to-system projections, conditional assumption closure, model
links, separate interface and contract-only composition, and auxiliary rules.
All cases are synthetic language-coverage tests, not representative projects.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib

JUDGMENTS={
 'B1':'bound', 'B2':'conditional_bound', 'D1':'delivery', 'D2':'delivery',
 'L1':'model_link', 'L2':'model_link', 'T1':'translation', 'T2':'translation',
 'K2':'assumption_closure', 'I12':'interface', 'VCT':'contract_only_composition',
 'N':'nonvacuity', 'H':'horizon_observability', 'E':'environment',
 'AUX_A':'auxiliary', 'AUX_B':'auxiliary', 'AUX_JOIN':'joint_auxiliary',
 'ALT_CERT':'alternative_contract_certificate',
}
MUST=('B1','B2','D1','D2','L1','L2','T1','T2','K2','I12','VCT','N','AUX_JOIN')
PROOF_METHODS={'enumeration','smt','proof_assistant'}
DEPENDENCIES={
 'B1':{'perception':'p1'},'D1':{'perception':'p1'},'T1':{'perception':'p1'},
 'L1':{'perception':'p1','architecture':'arch1'},'AUX_A':{'perception':'p1'},
 'B2':{'controller':'c1','arrival':'a1'},'D2':{'controller':'c1'},
 'T2':{'controller':'c1','arrival':'a1'},'L2':{'controller':'c1','architecture':'arch1'},
 'AUX_B':{'controller':'c1'}, 'K2':{'perception':'p1','arrival':'a1'},
 'I12':{'architecture':'arch1'},'VCT':{'architecture':'arch1'},
 'N':{'architecture':'arch1'},'H':{'architecture':'arch1'}, 'E':{'architecture':'arch1'},
}


def certificate(judgment,scope=('day',),*,id=None,version=None,status='proved',claim_kind='universal_model',
                integrity=True,checked=True,clock='tick_10ms_v1',interpretation='typed_lux_v1',method='enumeration',
                bound_ms=None):
    return {'id':id or 'cert_'+judgment, 'judgment':judgment, 'type':JUDGMENTS.get(judgment,'auxiliary'),
            'scope':list(scope),'versions':dict(DEPENDENCIES.get(judgment,{}) if version is None else version), 'status':status,'claim_kind':claim_kind,
            'integrity_checked':integrity,'certificate_checked':checked,'clock':clock,
            'interpretation':interpretation,'method':method,'proved_bound_ms':bound_ms}


def base():
    s=[];v={'perception':{},'controller':{}};links={'perception':{},'controller':{}}
    for i,(d1,d2,gap,trigger) in enumerate(((28,30,60,1),(29,31,55,2),(26,27,65,None))):
        sid='s'+str(i)
        row={'id':sid,'scope':'day','trigger_step':trigger,'detection_ms':d1,
             'controller_ms':d2,'arrival_gap_ms':gap,'perception_delivered':True,
             'controller_delivered':True,'response_ms':d1+d2 if trigger is not None else None}
        s.append(row)
        for comp,key in (('perception','detection_ms'),('controller','controller_ms')):
            vid=comp[0]+str(i)
            v[comp][vid]={'id':vid,'delay_ms':row[key],'delivered':row[comp+'_delivered'],
                          'arrival_gap_ms':gap,'triggered':trigger is not None}
            links[comp][sid]=vid
    baseline={'id':'baseline_complete','family':'complete','scope_atoms':['day'],
        'claim':{'kind':'universal_model','deadline_ms':60,'horizon_steps':20,'step_ms':10,
                 'versions':{'perception':'p1','controller':'c1','arrival':'a1','architecture':'arch1'},
                 'clock':'tick_10ms_v1','interpretation':'typed_lux_v1'},
        'applicability':{'day':'SAT'}, 'system_traces':s,'verification_traces':v,
        'model_links':{
           comp:{'mapping':dict(links[comp]),'preserves_absence':True,'signed':True,
                 'system_model':'system-v1','verifier_model':comp+'-verifier-v1'}
           for comp in ('perception','controller')},
        'interface':{'arrival_min_gap_ms':50,'interface_extra_ms':0,'event_correspondence':True,
                     'clock_correspondence':True},
        'branches':[{'id':'J1','stage_bounds_ms':{'perception':29,'controller':31},
                     'required':list(MUST),'aux_rules':[{'id':'pair','premises':['AUX_A','AUX_B'],'conclusion':'AUX_JOIN'}]}],
        'evidence':[certificate(j) for j in JUDGMENTS if j not in ('H','E','AUX_JOIN','ALT_CERT')],
        'actions':[],'model_counterexamples':[],'environment_nontrivial':False,
        'horizon_extension_checked':False}
    return baseline


def delete(c,j):
    c['evidence']=[e for e in c['evidence'] if e['judgment']!=j]
    return c


def action(j,*,id=None,cost=1.0,scope=('day',),outcome='proved',resource='default'):
    x=certificate(j,scope,id=id or ('task_'+j),status='proposed')
    x.update({'cost_units':float(cost),'scripted_outcome':outcome,'resource':resource})
    return x


def cases():
    cases=[]
    def add(name,family,c,expected):
        c['id']=name;c['family']=family;c['expected']=expected;cases.append(c)
    c=base();add('C_00','complete',c,'model_relative_supported')
    for i,(j,name) in enumerate((('K2','unclosed_assumption'),('L1','missing_model_link'),
       ('T2','missing_translation'),('I12','missing_interface'),('VCT','missing_contract_only_composition'),
       ('D1','missing_delivery'),('N','missing_nonvacuity_certificate'),
       ('AUX_B','joint_auxiliary_missing_part'),('B2','conditional_bound_missing'))):
        c=delete(base(),j);add('C_%02d'%(i+1),name,c,'open')
    c=base();c['evidence'][0]['versions']={'perception':'p0'};add('C_10','stale_model_version',c,'open')
    c=base();c['evidence'][0]['claim_kind']='finite_test';add('C_11','wrong_quantifier',c,'open')
    c=base();c['evidence'][0]['status']='inconclusive';add('C_12','inconclusive',c,'open')
    c=base();c['evidence'][0]['integrity_checked']=False;add('C_13','invalid_artifact',c,'open')
    c=base();c['model_links']['perception']['mapping'].pop('s1');add('C_14','partial_model_link',c,'open')
    c=base();c['model_links']['perception']['preserves_absence']=False;add('C_15','nonresponse_not_preserved',c,'open')
    c=base();c['verification_traces']['controller']['c1']['delay_ms']=40;add('C_16','bad_formula_translation',c,'open')
    c=base();c['system_traces'][1]['arrival_gap_ms']=30;c['verification_traces']['controller']['c1']['arrival_gap_ms']=30
    add('C_17','conditional_lemma_without_closure_truth',c,'open')
    c=base();c['branches'][0]['stage_bounds_ms']['perception']=30;add('C_18','contract_only_overbudget',c,'open')
    c=base();c['system_traces'][0]['trigger_step']=18
    add('C_19','late_hazard_horizon',c,'open')
    c=base();c['environment_nontrivial']=True;add('C_20','nontrivial_environment',c,'open')
    c=base();c['scope_atoms']=['day','twilight'];c['applicability']['twilight']='SAT'
    for t in deepcopy(c['system_traces']):
        t['id']='tw_'+t['id'];t['scope']='twilight';c['system_traces'].append(t)
        for comp,pre in (('perception','p'),('controller','c')):
            old=pre+t['id'][-1:];v=dict(c['verification_traces'][comp][old]);v['id']='tw_'+old
            c['verification_traces'][comp][v['id']]=v;c['model_links'][comp]['mapping'][t['id']]=v['id']
    for e in c['evidence']:e['scope']=['day','twilight']
    add('C_21','covered_scope_union',c,'model_relative_supported')
    c=deepcopy(c);c['evidence']=[{**e,'scope':['day']} if e['judgment']=='D1' else e for e in c['evidence']]
    add('C_22','partial_scope_coverage',c,'open')
    c=base();c['branches'].append({'id':'J2','stage_bounds_ms':{'perception':29,'controller':31},
         'required':list(MUST)+['ALT_CERT'],'aux_rules':[{'id':'altpair','premises':['AUX_A','AUX_B'],'conclusion':'AUX_JOIN'}]})
    add('C_23','alternative_branch_one_sufficient',c,'model_relative_supported')
    c=base();delete(c,'AUX_B');c['evidence'].append(certificate('AUX_B',status='invalid'))
    c['actions']=[action('AUX_B',outcome='proved')];add('C_24','candidate_not_acquired',c,'open')
    c=base();delete(c,'AUX_A');delete(c,'AUX_B')
    c['actions']=[action('AUX_A',cost=2),action('AUX_B',cost=3)]
    add('C_25','two_joint_candidate_auxiliaries',c,'open')
    c=base();c['model_counterexamples']=[{'id':'cx1','scope':'day','validated':True,'same_model':True,'violation':True}]
    add('C_26','model_counterexample',c,'model_refuted')
    c=base();c['applicability']['day']='UNKNOWN';add('C_27','unknown_applicability',c,'open')
    c=base();c['system_traces'][0]['perception_delivered']=False;c['system_traces'][0]['response_ms']=None
    c['verification_traces']['perception']['p0']['delivered']=False
    add('C_28','permitted_missing_event',c,'open')
    c=base();c['evidence'].append(certificate('B1',id='redundant_b1'));c['evidence'][0]['integrity_checked']=False
    add('C_29','redundant_proof_survives_corruption',c,'model_relative_supported')
    c=base();c['evidence'][0]['interpretation']='raw_camera_v2';add('C_30','changed_scope_measurement_meaning',c,'open')
    c=base();c['evidence'][0]['method']='finite_test_execution';add('C_31','method_unfit',c,'open')
    return cases


def renamed(c,iteration):
    """Structural renamings test ID/scope handling, NOT independent projects."""
    x=deepcopy(c);x.pop('expected',None);x['id']=f"R{iteration:02d}_{c['id']}"
    prefix=f'atom{iteration}_';mapping={a:prefix+a for a in x['scope_atoms']}
    x['scope_atoms']=[mapping[a] for a in x['scope_atoms']]
    x['applicability']={mapping[k]:v for k,v in x['applicability'].items()}
    for t in x['system_traces']:t['scope']=mapping[t['scope']]
    for e in x['evidence']+x['actions']:e['scope']=[mapping[a] for a in e['scope']]
    for z in x['model_counterexamples']:z['scope']=mapping[z['scope']]
    x['family']='renaming_'+c['family']
    return x



def extended_cases():
    """Additional requirements: nested aux, horizon, branches, dependencies."""
    rows=[]
    def record(tag,family,c,expected):
        c['id']='X_'+tag;c['family']=family;c['expected']=expected;rows.append(c)
    c=base();delete(c,'B1');delete(c,'B2')
    c['actions']=[action('B1',cost=3),action('B2',cost=2)]
    record('two_timing','joint_timing_candidates',c,'open')
    c=base();delete(c,'K2');c['actions']=[action('K2',cost=2)]
    record('closure_action','assumption_closure_candidate',c,'open')
    c=base();delete(c,'AUX_A');delete(c,'AUX_B');
    c['branches'][0]['aux_rules']=[{'id':'r1','premises':['AUX_A','AUX_B'],'conclusion':'AUX_JOIN'}]
    c['actions']=[action('AUX_A',cost=1),action('AUX_B',cost=1)]
    record('joint_pair','joint_aux_candidate',c,'open')
    c=base();c['system_traces'][0]['trigger_step']=19;c['horizon_extension_checked']=True
    c['evidence'].append(certificate('H'))
    record('late_closed','late_trigger_with_extension',c,'model_relative_supported')
    c=base();c['system_traces'][0]['trigger_step']=19;c['horizon_extension_checked']=True
    record('late_unproved','late_trigger_without_horizon_certificate',c,'open')
    c=base();c['environment_nontrivial']=True;c['environment_validated']=True
    c['evidence'].append(certificate('E'))
    record('env_closed','environment_with_proof',c,'model_relative_supported')
    c=base();c['branches'][0]['required']+=['ALT_CERT'];c['branches'].append({
         'id':'J2','stage_bounds_ms':{'perception':29,'controller':31},
         'required':list(MUST)+['ALT_CERT'],'aux_rules':[{'id':'alt','premises':['AUX_A','AUX_B'],'conclusion':'AUX_JOIN'}]})
    record('two_incomplete_branches','alternatives_both_incomplete',c,'open')
    c=base();delete(c,'B1');c['actions']=[action('B1',id='a1',cost=1),action('B1',id='a2',cost=2)]
    record('duplicate_repair','multiple_alternative_proofs',c,'open')
    c=base();delete(c,'AUX_A');delete(c,'AUX_B');
    c['actions']=[action('AUX_A',id='first',cost=2),action('AUX_B',id='second',cost=1)]
    c['actions'][1]['prerequisites']=['first']
    record('prerequisites','task_dependency_closure',c,'open')
    c=base();delete(c,'AUX_A');delete(c,'AUX_B');
    c['actions']=[action('AUX_A',id='a1',cost=1),action('AUX_B',id='b1',cost=1)]
    c['actions'][0]['incompatible']=['b1']
    record('incompatible','task_incompatibility',c,'open')
    c=base();c['evidence'][0]['versions']={'perception':'p1'};c['claim']['versions']['perception']='p2'
    record('historical_valid_current_ineligible','historical_vs_current_claim',c,'open')
    c=base();c['evidence'][0]['proved_bound_ms']=31
    record('weaker_bound','nonimplying_bound',c,'open')
    return rows


def constructed_campaign():
    initial=cases()+extended_cases()
    return initial+[renamed(c,i) for i in range(3) for c in initial]

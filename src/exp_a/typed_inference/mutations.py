"""Single-factor evidence mutations from a fully supported reference graph."""
from copy import deepcopy
from .cases import base
from .calculus import proof


def mutants():
    out=[]
    def add(code,variant,expect,desc):
        variant['id']='M_'+code;variant['family']='mutation';variant['mutation']=code
        variant['expected']=expect;variant['description']=desc;out.append(variant)
    c=base();add('intact',c,'model_relative_supported','unaltered accepted proof graph')
    c=base();c['versions']['perception']='p2';c['evidence'][0]['dependencies']={'perception':'p1'}
    add('model_version',c,'open','mutate dependency of a required auxiliary certificate')
    c=base();c['evidence'][0]['dependencies']={'arrival':'a2'}
    add('arrival_assumption',c,'open','unmatched arrival-profile assumption')
    c=base();c['evidence'][2]['status']='inconclusive'
    add('delivery_missing',c,'open','remove proof of event delivery')
    c=base();c['evidence'][1]['clock']='hardware_counter_v2'
    add('clock_interpretation',c,'open','alter clock basis of required proof')
    c=base();c['scope_atoms'].append('twilight');c['applicability']['twilight']='SAT';c['observability']['twilight']='established'
    for r in c['branches'][0]['rules']:r['scope_atoms'].append('twilight')
    add('scope_atom',c,'open','expand system scope without applicable proofs')
    c=base();c['evidence'][0]['kind']='finite_test'
    add('quantifier_downgrade',c,'open','replace model-universal proof with finite suite')
    c=base();c['evidence'][1]['integrity']=False
    add('artifact_corruption',c,'open','invalidate proof integrity')
    c=base();c['evidence'][0]['scope_semantics']='camera_raw_v3'
    add('physical_semantics',c,'open','measurement version has no mapping certificate')
    c=base();c['branches'][0]['rules'][2]['covers_nonresponse']=False
    add('missing_response',c,'open','composition link ignores dropped response events')
    c=base();c['branches'][0]['rules'][1]['assumptions_enumerated']=False
    add('unclosed_assumptions',c,'open','contract-only composition is not assumption closed')
    c=base();c['evidence'][0]['method']='test_run'
    add('invalid_method',c,'open','test method cannot establish universal')
    c=base();c['evidence'].append(proof('aux_control',['day'],id='redundant_ctrl'))
    c['evidence'][1]['integrity']=False
    add('redundant_cert_corruption',c,'model_relative_supported','valid independent redundant proof retains support')
    c=base();c['counterexamples']=[{'validated':True,'violates_system_response':True,'atom':'day','scope_semantics':'lux-v1','clock':'sim-v1','dependencies':{'perception':'p1'}}]
    add('validated_counterexample',c,'refuted','true finite-model counterexample refutes universal claim')
    c=base();c['counterexamples']=[{'validated':False,'violates_system_response':True,'atom':'day','scope_semantics':'lux-v1','clock':'sim-v1','dependencies':{'perception':'p1'}}]
    add('unvalidated_counterexample',c,'model_relative_supported','invalid witness does not refute accepted proof')
    return out

"""Single-factor safety-inference mutations. Never infer operational failure rates."""
from copy import deepcopy
from .cases import base,certificate


def campaign():
    out=[]
    def add(name,fn,expect):
        case=base();fn(case);case['id']='S_'+name;case['family']='single_factor_mutation';case['expected']=expect
        case['mutation']=name;out.append(case)
    add('intact',lambda c:None,'model_relative_supported')
    add('delete_model_link_certificate',lambda c:c['evidence'].__setitem__(4,{**c['evidence'][4],'status':'invalid'}),'open')
    add('delete_arrival_closure',lambda c:c['evidence'].__setitem__(8,{**c['evidence'][8],'status':'inconclusive'}),'open')
    add('remove_delivery',lambda c:[c['evidence'].remove(e) for e in c['evidence'][:] if e['judgment']=='D2'],'open')
    add('replace_model_proof_with_test',lambda c:c['evidence'][0].update(claim_kind='finite_test'),'open')
    add('clock_mismatch',lambda c:c['evidence'][0].update(clock='hardware-v2'),'open')
    add('scope_interpretation_change',lambda c:c['evidence'][0].update(interpretation='raw_lux_v4'),'open')
    add('integrity_corruption',lambda c:c['evidence'][0].update(integrity_checked=False),'open')
    add('missing_event_map',lambda c:c['model_links']['controller'].update(preserves_absence=False),'open')
    add('incomplete_mapping',lambda c:c['model_links']['controller']['mapping'].pop('s0'),'open')
    add('bad_verifier_projection',lambda c:c['verification_traces']['perception']['p0'].update(delay_ms=200),'open')
    add('late_trigger',lambda c:c['system_traces'][0].update(trigger_step=20),'open')
    add('missing_n',lambda c:[c['evidence'].remove(e) for e in c['evidence'][:] if e['judgment']=='N'],'open')
    add('target_bound_violated',lambda c:c['system_traces'][0].update(detection_ms=90),'open')
    add('controller_arrival_changed',lambda c:c['system_traces'][1].update(arrival_gap_ms=15),'open')
    add('wrong_current_version',lambda c:c['claim']['versions'].update(perception='p-v2'),'open')
    # Version signatures declare the relevant dependencies rather than match empty maps.
    def stale(c):c['evidence'][0]['versions']={'perception':'p1'};c['claim']['versions']['perception']='p2'
    add('stale_required_version',stale,'open')
    add('inconclusive_not_proof',lambda c:c['evidence'][0].update(status='inconclusive'),'open')
    add('invalid_not_refutation',lambda c:c['evidence'][0].update(status='invalid'),'open')
    add('valid_counterexample',lambda c:c['model_counterexamples'].append({'id':'M','scope':'day','validated':True,'same_model':True,'violation':True}),'model_refuted')
    add('unvalidated_counterexample',lambda c:c['model_counterexamples'].append({'id':'M','scope':'day','validated':False,'same_model':True,'violation':True}),'model_relative_supported')
    add('conditional_lemma_without_closure',lambda c:c['evidence'][8].update(status='invalid'),'open')
    add('unrelated_invalid_proof',lambda c:c['evidence'].append(certificate('ALT_CERT',status='invalid')),'model_relative_supported')
    add('redundant_valid_proof',lambda c:(c['evidence'].append(certificate('B1',id='redundant')),
                                   c['evidence'][0].update(integrity_checked=False)),'model_relative_supported')
    add('nontrivial_unestablished_env',lambda c:c.update(environment_nontrivial=True),'open')
    add('zero_hazard_witness',lambda c:[x.update(trigger_step=None) for x in c['system_traces']],'open')
    def skipped_required(c):
        c['branches'][0]['required'].remove('L1')
        c['evidence']=[e for e in c['evidence'] if e['judgment']!='L1']
    add('omitted_required_link_in_branch',skipped_required,'open')
    add('system_response_dropped_despite_stage_outputs',lambda c:c['system_traces'][0].update(response_ms=None),'open')
    return out

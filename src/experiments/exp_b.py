"""Experiment B: audited finite-test replay and externally specified proof evidence.

B1 remains SYNTHETIC. B2-FORMAL uses independently published Pacti AEB
invariant clauses with measured LP verification; NOT real RGB/dynamic CARLA.
"""
from __future__ import annotations
from collections import Counter
from copy import deepcopy
from .common import ROOT, digest, read_jsonl, write_json, write_csv, write_jsonl
from .pacti_model import all_checks

SCOPE_ATOMS=['day|clear','night|clear']
OLD='synthetic_day_v1'; NEW='synthetic_mixed_v2'


def audit_synthetic():
    raw_episodes=read_jsonl(ROOT/'data/b1_original_episodes.jsonl')
    raw_evidence=read_jsonl(ROOT/'data/b1_original_evidence.jsonl')
    records=read_jsonl(ROOT/'data/b1_synthetic_records.jsonl')
    eps={e['run_id']:e for e in raw_episodes};evid={e['run_id']:e for e in raw_evidence}
    if not (len(eps)==len(evid)==len(records)==360):raise AssertionError('missing/duplicate synthetic inputs')
    result=[]
    for r in records:
        id=r['run_id'];e=eps[id];v=evid[id]
        if digest(e)!=r['provenance']['episode_sha256'] or digest(v)!=r['provenance']['evidence_sha256']:
            raise AssertionError(f'original record digest mismatch {id}')
        if r['claim_kind']!='Qtest' or r['universal_model_claim_supported'] or r['admissible_for_universal_leaf_types']:
            raise AssertionError('unsafe finite -> universal evidence promotion')
        if r['versions']['perception']!=e['model_version']:
            raise AssertionError('mismatched version')
        if r['episode_status'] != e['response']['verdict'] and not (r['episode_status']=='not_applicable' and e['response']['verdict']=='not_applicable'):
            raise AssertionError(f'episode verdict mismatch {id}')
        expected='pass' if e['hazard_interval_s'] is not None and e['onset_interval_s'] is not None and e['onset_interval_s']['hi']-e['hazard_interval_s']['lo']<=e['deadline_s']+1e-9 else 'not_applicable' if e['hazard_interval_s'] is None else None
        if expected and expected!=r['episode_status']:raise AssertionError(f'independent deadline check mismatch {id}')
        result.append({'run_id':id,'version':e['model_version'],'scope':r['scope_atom'],
                       'status':r['episode_status'],'source':'SYNTHETIC_1D','claim_kind':'Qtest',
                       'original_integrity':'verified_from_archived_input_hashes'})
    return result


def _eligible(run,req):
    """Recheck each test witness, never trust an asserted pass bit alone."""
    if run is None:return 'missing'
    if not run.get('integrity_valid',True):return 'ambiguous_integrity'
    if run['run_id']!=req['run_id']:return 'ambiguous_run_id'
    # When an independently frozen payload digest is available, an arbitrary
    # truthy 'integrity_valid' flag is insufficient to admit the record.
    if 'expected_payload_sha256' in req:
        if 'payload' not in run or digest(run['payload'])!=req['expected_payload_sha256']:
            return 'ambiguous_integrity'
    if run['version']!=req['version']:return 'stale'
    if run['scope']!=req['scope']:return 'ambiguous_scope'
    if run.get('oracle_version','interval_v1')!=req.get('oracle_version','interval_v1'):
        return 'ambiguous_oracle'
    if run.get('clock','offline_physics_tick_v1')!='offline_physics_tick_v1':return 'ambiguous_clock'
    if run.get('claim_kind','Qtest')!='Qtest':return 'wrong_quantifier'
    return run['status']


def suite_gate(requirements,ledger):
    """Finite all-runs-pass suite: fail > unknown > missing/open > pass.

    Historical stale records are not current facts. No-trigger is 'open' for
    mandatory triggered executions and never increments test coverage.
    """
    if len({r['run_id'] for r in requirements})!=len(requirements):
        raise ValueError('duplicate mandatory run ID falsely claims independent executions')
    keyed={}
    for rec in ledger:keyed.setdefault(rec['run_id'],[]).append(rec)
    admitted=[];rejected=[];missing=[];ambiguous=[];fail=[];no_trigger=[]
    for req in requirements:
        options=keyed.get(req['run_id'],[])
        classes=[(r,_eligible(r,req)) for r in options]
        # Deduplicate identical admissible witness IDs: duplicates never count
        # as extra independent observations or replace a mandatory ID.
        passed=[r for r,c in classes if c in ('pass','fail','unknown','not_applicable')]
        if len({(r['run_id'],r['version'],r['scope']) for r in passed})>1:
            ambiguous.append(req['run_id']);continue
        if passed:
            statuses={r['status'] for r in passed}
            if len(statuses)>1:ambiguous.append(req['run_id']);continue
            s=next(iter(statuses));admitted.append(req['run_id'])
            if s=='fail':fail.append(req['run_id'])
            elif s=='unknown':ambiguous.append(req['run_id'])
            elif s=='not_applicable':no_trigger.append(req['run_id']);missing.append(req['run_id'])
        elif classes:
            if any(x[1].startswith('ambiguous') or x[1]=='wrong_quantifier' for x in classes):
                ambiguous.append(req['run_id'])
            else:missing.append(req['run_id'])
        else:missing.append(req['run_id'])
        rejected.extend({'run_id':r['run_id'],'reason':code} for r,code in classes
                        if code not in ('pass','fail','unknown','not_applicable'))
    verdict=('fail' if fail else 'unknown' if ambiguous else 'open' if missing else 'pass')
    return {'verdict':verdict,'mandatory':len(requirements),'admitted':len(admitted),
            'missing':missing,'ambiguous':ambiguous,'failing':fail,'no_trigger':no_trigger,
            'rejected':rejected,'universal_model_supported':False}


def reference_suite(requirements,ledger):
    """Independent per-run reconstruction with direct truth-table aggregation."""
    if len({r['run_id'] for r in requirements})!=len(requirements):
        raise ValueError('duplicate mandatory run ID')
    import hashlib,json
    results=[]
    for q in requirements:
        seen=[r for r in ledger if r['run_id']==q['run_id']]
        valid=[];bad=[]
        for r in seen:
            match=(r.get('version')==q['version'] and r.get('scope')==q['scope'] and
                   r.get('claim_kind','Qtest')=='Qtest' and r.get('oracle_version','interval_v1')==q.get('oracle_version','interval_v1')
                   and r.get('clock','offline_physics_tick_v1')=='offline_physics_tick_v1'
                   and r.get('integrity_valid',True)
                   and ('expected_payload_sha256' not in q or
                        ('payload' in r and hashlib.sha256(json.dumps(r['payload'],sort_keys=True,
                         separators=(',',':'),allow_nan=False).encode()).hexdigest()==q['expected_payload_sha256'])))
            (valid if match else bad).append(r)
        if len({r['status'] for r in valid})>1:results.append('unknown')
        elif any(r['status']=='fail' for r in valid):results.append('fail')
        elif any(r['status']=='unknown' for r in valid) or \
                (not valid and bad and any(r.get('version')==q['version'] for r in bad)):
            results.append('unknown')
        elif any(r['status']=='pass' for r in valid):results.append('pass')
        else:results.append('open')
    return 'fail' if 'fail' in results else 'unknown' if 'unknown' in results else 'open' if 'open' in results else 'pass'


def transition_campaign(recs):
    """Same targeted test family through scope and model changes; historical rows persist."""
    by={(v,s):[r for r in recs if r['version']==v and r['scope']==s and r['status']=='pass']
        for v in (OLD,NEW) for s in SCOPE_ATOMS}
    for arr in by.values():arr.sort(key=lambda x:x['run_id'])
    pre=lambda version,scope,rs:[{'run_id':r['run_id'],'version':version,'scope':scope,
                                  'oracle_version':'interval_v1'} for r in rs]
    day_old=by[(OLD,'day|clear')][:6];night_old=by[(OLD,'night|clear')][:6]
    day_new=by[(NEW,'day|clear')][:6];night_new=by[(NEW,'night|clear')][:6]
    r_old=pre(OLD,'day|clear',day_old)+pre(OLD,'night|clear',night_old)
    r_new=pre(NEW,'day|clear',day_new)+pre(NEW,'night|clear',night_new)
    ledger=[];states=[]
    def add(name,requirements,extra=()):
        seen=ledger+list(extra);g=suite_gate(requirements,seen)
        ref=reference_suite(requirements,seen)
        if g['verdict']!=ref:raise AssertionError(f'suite ref disagreement {name}: {g["verdict"]} vs {ref}')
        states.append({'step':len(states)+1,'change':name,'active_model':requirements[0]['version'],
                       'active_scopes':sorted({x['scope'] for x in requirements}),
                       'suite_verdict':g['verdict'],'mandatory':g['mandatory'],
                       'admitted':g['admitted'],'missing_count':len(g['missing']),
                       'rejected_count':len(g['rejected']), 'invalid_originals_retained':len(ledger),
                       'universal_model_supported':g['universal_model_supported']})
    ledger+=day_old;add('baseline_day_v1',r_old[:6])
    add('scope_expand_day_plus_night_missing',r_old)
    ledger+=night_old;add('acquire_night_v1_finite_test',r_old)
    extra=[{**day_old[0],'integrity_valid':False,'oracle_version':'old_oracle'}]
    add('add_unusable_redundant_record_without_poisoning',r_old,extra)
    add('version_change_to_v2_stale_history',r_new)
    ledger+=day_new;add('acquire_v2_day_only',r_new)
    ledger+=night_new;add('acquire_v2_night',r_new)
    extra=[{**night_new[0],'oracle_version':'revoked_oracle'}]
    add('stale_auxiliary_oracle_rejected',r_new,extra)
    return states,r_old,r_new,ledger


def faults(recs,requirements,ledger):
    """Targeted integrity/version/scope/oracle interactions; NO frequency inference."""
    selected=next(r for r in ledger if r['run_id']==requirements[0]['run_id'])
    def make(name,mod,expected,rule):
        edited=[dict(r) for r in ledger if r['run_id']!=selected['run_id']]
        edited.append(mod)
        verdict=suite_gate(requirements,edited)['verdict'];ref=reference_suite(requirements,edited)
        return {'name':name,'expected_verdict':expected,'actual':verdict,'reference':ref,
                'agreement':verdict==ref==expected,'target_rule':rule}
    changed=[
        ('bad_integrity',{'integrity_valid':False},'unknown','evidence integrity'),
        ('wrong_oracle',{'oracle_version':'revised_invalid_oracle'},'unknown','oracle provenance'),
        ('wrong_clock',{'clock':'unmapped_new_clock'},'unknown','timestamp semantics'),
        ('wrong_scope',{'scope':'uncalibrated_lux'},'unknown','scope semantics'),
        ('wrong_quantifier',{'claim_kind':'universal_model'},'unknown','finite-test cannot prove universal'),
        ('wrong_version',{'version':'historical_p0'},'open','stale version not admitted'),
        ('no_trigger',{'status':'not_applicable'},'open','no-trigger is unexecuted mandatory obligation'),
        ('failed_triggered',{'status':'fail'},'fail','admissible all-runs-pass failure'),
        ('unknown_timing',{'status':'unknown'},'unknown','inconclusive required observation'),
        ('combined_version_oracle',{'version':'old','oracle_version':'old'},'open','multi-factor history exclusion'),
        ('combined_clock_scope',{'clock':'new','scope':'other'},'unknown','multi-factor ambiguity'),
    ]
    out=[]
    for name,change,expected,rule in changed:
        out.append(make(name,{**selected,**change},expected,rule))
    # Adversarial repeated-witness and integrity scenarios. The frozen
    # requirement ledger is the trusted source of expected payload hash.
    def custom(name,reqs,edited,expect,rule):
        try:
            observed=suite_gate(reqs,edited)['verdict']
            reference=reference_suite(reqs,edited)
        except ValueError:
            observed=reference='invalid_suite_configuration'
        out.append({'name':name,'expected_verdict':expect,'actual':observed,
                    'reference':reference,'agreement':observed==reference==expect,
                    'target_rule':rule})
    custom('duplicate_identical_same_run',requirements,ledger+[dict(selected)],
           'pass','duplicate cannot create an independent new witness')
    custom('duplicate_conflicting_same_run',requirements,ledger+[{**selected,'status':'fail'}],
           'unknown','conflicting observations for one mandatory run are ambiguous')
    custom('duplicate_stale_auxiliary',requirements,ledger+[{**selected,'version':'old_model'}],
           'pass','invalid supplementary witness does not poison a complete valid suite')
    custom('missing_required_witness',requirements,[r for r in ledger if r['run_id']!=selected['run_id']],
           'open','missing execution is not successful evidence')
    custom('duplicate_required_run_id',requirements+[requirements[0]],ledger,
           'invalid_suite_configuration','mandatory coverage denominator must contain unique IDs')
    payload={'events':[10,20,30],'model':'synthetic_v2'}
    frozen_req=[dict(r) for r in requirements]
    frozen_req[0]['expected_payload_sha256']=digest(payload)
    valid_with_payload=[{**r,'payload':payload} if r['run_id']==selected['run_id'] else r for r in ledger]
    custom('trusted_payload_digest_valid',frozen_req,valid_with_payload,'pass',
           'published expected hash authenticates evidence content')
    tampered=[{**r,'payload':{'events':[10,20,999],'model':'synthetic_v2'}}
              if r['run_id']==selected['run_id'] else r for r in ledger]
    custom('forged_payload_with_old_integrity_flag',frozen_req,tampered,'unknown',
           'independent frozen digest defeats mutable integrity flag')
    custom('forged_declared_hash',frozen_req,[{**r,'payload':payload,'payload_sha256':'fake'}
              if r['run_id']==selected['run_id'] else r for r in ledger],'pass',
           'self-declared digest ignored; trusted frozen requirement is binding')
    return out


def external_formal_transitions(verified):
    """Pacti-derived one-step formal evidence: distinct from B1 finite tests."""
    by={x['task']:x for x in verified}
    def ok(task):return by[task]['status']=='checked_exact_rational_implication'
    return [
        {'change':'pacti_urgent_v1_all_needed_contract_premises','scope':'urgent','vehicle':'v1','verdict':'contract_fragment_supported' if ok('urgent_response') else 'open',
         'admitted_proof':['urgent_response'] if ok('urgent_response') else [],'missing':[],
         'meaning':'only a conditional contract-fragment result; the complete system claim remains open pending actual model-link/interface/nonvacuity certificates'},
        {'change':'pacti_clear_v1_compatible_ge20','scope':'clear_d_ge20','vehicle':'v1','verdict':'contract_fragment_supported' if ok('clear_response') and ok('clear_closure_supported') else 'open',
         'admitted_proof':['clear_response','clear_closure_supported'] if ok('clear_response') and ok('clear_closure_supported') else [],'missing':[],
         'meaning':'only an assumption-closed source-invariant fragment, not a complete system-level assurance claim'},
        {'change':'pacti_clear_expand_to_ge16','scope':'clear_d_ge16','vehicle':'v1','verdict':'open',
         'admitted_proof':['clear_response'] if ok('clear_response') else [],
         'missing':['clear_vehicle_assumption_closure'],
         'meaning':'independent HiGHS witness refutes attempted closure on expanded scope; not an operational failure'},
        {'change':'pacti_vehicle_v2_old_tracking_proof_stale','scope':'urgent','vehicle':'v2','verdict':'open',
         'admitted_proof':[], 'missing':['vehicle_tracking_v2_compatible_proof'],
         'meaning':'old proof remains historically true for vehicle-v1 but unusable for vehicle-v2'},
        {'change':'pacti_vehicle_v2_target_urgent_le_half','scope':'urgent','vehicle':'v2','verdict':'model_refuted',
         'admitted_proof':[], 'missing':['new_target_or_design'],
         'meaning':'countermodel v_next=0.7 to tightened one-step v_next<=0.5 in deliberately modified linear model'},
    ]


def run(out):
    out=__import__('pathlib').Path(out);out.mkdir(parents=True,exist_ok=True)
    recs=audit_synthetic();states,r_old,r_new,ledger=transition_campaign(recs)
    mutations=faults(recs,r_new,ledger)
    if not all(x['agreement'] for x in mutations):
        raise AssertionError(f'fault/oracle disagreement: {[x for x in mutations if not x["agreement"]]}')
    checks=all_checks(repeats=5)
    external_states=external_formal_transitions(checks)
    write_jsonl(out/'b1_integrity_rechecks.jsonl',recs)
    write_csv(out/'b1_transition_history.csv',states)
    write_csv(out/'b1_fault_mutations.csv',mutations)
    write_json(out/'b2_external_contract_proofs.json',checks)
    write_json(out/'b2_external_scope_version_history.json',external_states)
    stats=Counter(r['status'] for r in recs)
    result={'n_b1_synthetic_records':len(recs),'synthetic_status_counts':dict(stats),
            'n_integrity_agreements':len(recs),'n_timeline_states':len(states),
            'n_mutations':len(mutations),'n_mutation_reference_agreements':sum(x['agreement'] for x in mutations),
            'external_source':'Pacti AEB GR(1) source invariant fragment, not original library execution',
            'n_external_implication_tasks':len(checks),
            'n_exact_rational_implications':sum(x['status']=='checked_exact_rational_implication' for x in checks),
            'n_refuted_by_lp_witness':sum(x['status']=='refuted_by_linear_witness' for x in checks),
            'n_exact_rational_counterexamples':sum(bool(x.get('checked_rational_counterexample')) for x in checks),
            'n_actual_carla_episodes':0,'n_actual_public_image_evaluations':0,
            'external_formal_not_real_vision':True}
    write_json(out/'b_summary.json',result)
    return result

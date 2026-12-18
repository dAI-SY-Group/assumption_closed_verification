"""Detailed auditable B finite-test faults, change ledger, and external proof link."""
from pathlib import Path
import csv,json
from experiments.common import ROOT,write_json,write_csv
from experiments.exp_b import audit_synthetic,suite_gate,reference_suite,transition_campaign,OLD,NEW,SCOPE_ATOMS

AFFECTED={
 'bad_integrity':'content hash / integrity', 'wrong_oracle':'oracle revision',
 'wrong_clock':'clock interpretation', 'wrong_scope':'scope label',
 'wrong_quantifier':'claim quantifier','wrong_version':'model version',
 'no_trigger':'independent hazard observation','failed_triggered':'test outcome',
 'unknown_triggered':'test outcome','missing_required':'mandatory run ID',
 'duplicate_run':'unique-run/witness identifier',
}

def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    records=audit_synthetic()
    old=ROOT/'results/B'
    faults=list(csv.DictReader((old/'b1_fault_mutations.csv').open()))
    detailed=[]
    for x in faults:
        assert x['expected_verdict']==x['actual']==x['reference']
        detailed.append({'id':x['name'],'affected_field_or_condition':AFFECTED.get(x['name'],x['target_rule']),
                         'expected_verdict':x['expected_verdict'],'observed_verdict':x['actual'],
                         'independent_reference_verdict':x['reference'],
                         'responsible_admission_guard':x['target_rule'],'agrees':True,
                         'effect':'synthetic fault injection; not an observed AEB failure'})
    states,old_req,new_req,ledger=transition_campaign(records)
    by={(v,s):sorted([r for r in records if r['version']==v and r['scope']==s and r['status']=='pass'],
                      key=lambda r:r['run_id'])[:6] for v in (OLD,NEW) for s in SCOPE_ATOMS}
    # Build a separate detailed replay of the exact eight recorded transition
    # states, so immutable admitted/absent/extra witness IDs can be audited.
    old_day=by[(OLD,'day|clear')];old_night=by[(OLD,'night|clear')]
    new_day=by[(NEW,'day|clear')];new_night=by[(NEW,'night|clear')]
    old_req_day=[x for x in old_req if x['scope']=='day|clear']
    change_configs=[
        (old_req_day,old_day,[]),
        (old_req,old_day,[]),
        (old_req,old_day+old_night,[]),
        (old_req,old_day+old_night,[{**old_day[0],'integrity_valid':False,'oracle_version':'old_oracle'}]),
        (new_req,old_day+old_night,[]),
        (new_req,old_day+old_night+new_day,[]),
        (new_req,old_day+old_night+new_day+new_night,[]),
        (new_req,old_day+old_night+new_day+new_night,[{**new_night[0],'oracle_version':'revoked_oracle'}]),
    ]
    transitions=[]
    for step,((req,available,extra),legacy) in enumerate(zip(change_configs,states),1):
        g=suite_gate(req,available+extra)
        if g['verdict']!=legacy['suite_verdict']:raise AssertionError('changed transition mismatch')
        have=sorted({r['run_id'] for r in available if r['run_id'] in {q['run_id'] for q in req}})
        transitions.append({'step':step,'event':legacy['change'], 'active_scope_atoms':legacy['active_scopes'],
              'active_model_version':legacy['active_model'],
              'required_run_ids':[r['run_id'] for r in req],
              'admitted_matching_run_ids':have,
              'missing_run_ids':g['missing'], 'ambiguous_run_ids':g['ambiguous'],
              'failing_run_ids':g['failing'], 'rejected_records':g['rejected'],
              'historical_record_ids':[r['run_id'] for r in available],
              'suite_verdict':g['verdict'],'model_universal_supported':False,
              'original_sha256_vs_oracle':'Distinct integrity and semantic checks'})
    assert len(detailed)==19 and len(transitions)==8
    write_csv(output/'b_mutation_line_items.csv',detailed)
    write_json(output/'b_evidence_change_history.json',transitions)
    write_json(output/'b_review_summary.json',{
        'synthetic_original_records':len(records),
        'synthetic_statuses':{k:sum(x['status']==k for x in records) for k in ('pass','fail','unknown','not_applicable')},
        'faults':len(detailed),'fault_reference_agreement':sum(x['agrees'] for x in detailed),
        'distinct_version_change_steps':len(transitions),
        'external_source_linked_abstract_contract_not_perception_data':True,
        'real_public_data_or_CARLA_runs':0,
        'integrity_is_not_semantic_truth':True})
    return transitions

if __name__=='__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'results/B')

"""Experiment A: explicit explanation and cross-artifact compatibility.

Candidate gate: backward leaves using the implemented proof-rule expander.
Reference: independently coded propositional/finite-trace entailment with
search over admissible evidence-context groups.
Eqs. 18-22 and the round-ten review.  No inference about real road safety.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import combinations
from exp_a.finite_calculus.cases import base, certificate, action, constructed_campaign
from exp_a.finite_calculus.mutations import campaign as single_factor_mutations
from exp_a.finite_calculus.engine import obligation_graph, _admit_record, _known, qualify, minimal_portfolios
from exp_a.finite_calculus.semantic_oracle import reference_verdict, reference_required_leaves, _trusted, reference_portfolios
from .common import write_json, write_csv, write_jsonl


def _allowed_profiles(records, bridges=()):
    """Conservative policy: no cross-profile merge on a mere 'checked' flag.

    A sound translation backend for arbitrary proof-context changes is outside
    the implemented fragment. Keep historical evidence and leave mixed-profile
    system claims open until a real checked translation is supplied.
    """
    return [frozenset({p}) for p in sorted({e.get('proof_context') for e in records
                                             if e.get('proof_context')})] or [frozenset()]


def _keep(record,profile,branch_id,case):
    guard=record.get('contract_branch')
    if guard is not None and guard!=branch_id:return False
    if record.get('proof_context') and record['proof_context'] not in profile:return False
    if record.get('units') and record['units']!=case['claim'].get('units','m/s'):return False
    if record.get('scope_partition') and record['scope_partition']!=case['claim'].get('scope_partition','physical_v1'):return False
    return True


def _subcase(case,branch,profile):
    c=deepcopy(case)
    c['branches']=[deepcopy(branch)]
    c['evidence']=[e for e in c['evidence'] if _keep(e,profile,branch['id'],case)]
    c['actions']=[a for a in c['actions'] if _keep(a,profile,branch['id'],case)]
    return c


def gate(case, *, hypothetical=()):
    """Acceptance with proof-bearing *compatible* evidence subsets.

    A live counterexample has priority. An unknown applicability cannot
    become vacuous acceptance. Evidence history is never mutated.
    """
    if any(z['validated'] and z['violation'] and z['same_model'] and z['scope'] in case['scope_atoms']
           for z in case['model_counterexamples']):
        return {'verdict':'model_refuted','blockers':[], 'selected_branch':None,
                'proof_context':[], 'alternative_branches':[],'explanations':[]}
    if any(case['applicability'].get(atom)!='SAT' for atom in case['scope_atoms']):
        bad=[f'applicability:{atom}' for atom in case['scope_atoms'] if case['applicability'].get(atom)!='SAT']
        return {'verdict':'open','blockers':bad,'selected_branch':None,
                'proof_context':[],'alternative_branches':[],'explanations':[]}
    options=[]
    for branch in case['branches']:
        contexts=_allowed_profiles(case['evidence']+list(hypothetical),case.get('profile_bridges',[]))
        for ctx in contexts:
            c=_subcase(case,branch,ctx)
            chosen=[a for a in hypothetical if _keep(a,ctx,branch['id'],case)]
            verdict=qualify(c,hypothetical=chosen)['verdict']
            missed=set();scoped=[]
            for atom in case['scope_atoms']:
                g=obligation_graph(c,branch,atom)
                known=_known(c,branch,atom,chosen)
                leaf=sorted(set(g['derived_leaves'])-known)
                req=sorted(set(g['required_judgments'])-known)
                missed.update(f'{branch["id"]}/{atom}/{p}' for p in leaf)
                scoped.append({'atom':atom,'leaf_missing':leaf,'required_missing':req,
                               'leaf_count':len(g['derived_leaves']), 'joint_rules':g['joint_auxiliary_edges']})
            if verdict in ('model_relative_supported','candidate_feasible') and not missed:
                result={'verdict':verdict,'blockers':[],'selected_branch':branch['id'],
                        'proof_context':sorted(ctx),'alternative_branches':[], 'explanations':scoped}
                return result
            options.append({'branch':branch['id'],'profile':sorted(ctx),
                            'missing':sorted(missed),'explanations':scoped,'status':verdict})
    best=min(options,key=lambda x:(len(x['missing']),x['missing'])) if options else None
    return {'verdict':'open','blockers':best['missing'] if best else ['no_branch'],
            'selected_branch':None,'proof_context':best['profile'] if best else [],
            'alternative_branches':options,'explanations':best['explanations'] if best else []}


def oracle(case):
    """Independent finite reference: proposition/trace enumeration oracle.

    Unlike gate(), this code does not use gate(), _known(), or obligation_graph()
    to determine support or the atom-level leaf truth set.
    """
    if any(z['validated'] and z['violation'] and z['same_model'] and z['scope'] in case['scope_atoms']
           for z in case['model_counterexamples']):
        return {'verdict':'model_refuted','blockers':set(),'branches':[]}
    if any(case['applicability'].get(a)!='SAT' for a in case['scope_atoms']):
        return {'verdict':'open','blockers':{f'applicability:{a}' for a in case['scope_atoms']
                                           if case['applicability'].get(a)!='SAT'},'branches':[]}
    alternatives=[]
    # Independent group assembly deliberately uses disjoint evidence slices;
    # must never take union of incompatible bundle facts.
    for b in case['branches']:
        # Independent reference context partition: no reliance on the
        # candidate evaluator's grouping or bridging helper.
        raw_profiles={r['proof_context'] for r in case['evidence']
                      if r.get('proof_context') not in (None,'')}
        groups=([{one} for one in sorted(raw_profiles)] if raw_profiles else [set()])
        for group in groups:
            records=[]
            for e in case['evidence']:
                if e.get('contract_branch') not in (None,b['id']):continue
                if e.get('proof_context') and e['proof_context'] not in group:continue
                if e.get('units') and e['units']!=case['claim'].get('units','m/s'):continue
                if e.get('scope_partition') and e['scope_partition']!=case['claim'].get('scope_partition','physical_v1'):continue
                records.append(e)
            alt=deepcopy(case);alt['branches']=[deepcopy(b)];alt['evidence']=records
            status=reference_verdict(alt)
            missing=set()
            for atom in case['scope_atoms']:
                expected=reference_required_leaves(alt,b,atom)
                admitted={e['judgment'] for e in records if _trusted(e,alt,atom,b)}
                missing.update(f'{b["id"]}/{atom}/{x}' for x in expected-admitted)
            if status=='model_relative_supported':
                return {'verdict':status,'blockers':set(),'branches':[]}
            alternatives.append({'branch':b['id'],'profile':sorted(group),'blockers':missing})
    best=min(alternatives,key=lambda x:(len(x['blockers']),sorted(x['blockers']))) if alternatives else None
    return {'verdict':'open','blockers':best['blockers'] if best else {'no_branch'},
            'branches':alternatives}


def mutations():
    """Deliberately constructed 2- and 3-factor interactions (not independent projects)."""
    rows=[]
    def add(name,group,c):c['id']='I_'+name;c['family']=group;c.pop('expected',None);rows.append(c)
    c=base();c['claim']['units']='m/s';
    for e in c['evidence']:
        if e['judgment']=='B1':e['proof_context']='arrival_profile_v1'
        if e['judgment']=='B2':e['proof_context']='arrival_profile_v2'
    add('context_conflict','cross_artifact_mismatch',c)
    c=deepcopy(c);c['profile_bridges']=[{'profiles':['arrival_profile_v1','arrival_profile_v2'],
                                         'checked':True,'certificate_kind':'profile_translation'}]
    add('unverified_bridge_marker_rejected','unverified_compatibility',c)
    c=base();c['evidence'][0]['versions']={'perception':'p0'}
    c['evidence'][1]['units']='km/h'
    add('version_plus_unit','two_factor_incompatibility',c)
    c=base();c['scope_atoms']=['day','night'];c['applicability']['night']='UNKNOWN'
    c['claim']['versions']['arrival']='a2'
    add('scope_plus_arrival','two_factor_scope_arrival',c)
    c=base();c['evidence'][0]['status']='refuted';c['claim']['versions']['perception']='p2'
    c['evidence'][3]['proof_context']='legacy_sensor_scale'
    add('refute_version_semantics','three_factor_incompatibility',c)
    c=base();c['evidence'][0]['contract_branch']='J2'
    add('wrong_branch_no_alternative','branch_scope',c)
    c=base();c['branches'].append({'id':'J2','stage_bounds_ms':{'perception':29,'controller':31},
                                  'required':list(c['branches'][0]['required']),
                                  'aux_rules':deepcopy(c['branches'][0]['aux_rules'])})
    c['evidence'][0]['contract_branch']='J2'
    add('alternative_branch_exclusive','alternative_branch',c)
    c=base();c['evidence'].append({**certificate('B1',id='external_invalid'), 'proof_context':'orphan'})
    add('unused_incompatible_extra','redundant_evidence',c)
    c=base();c['evidence'][0]['scope_partition']='unknown_partition_v2'
    add('partition_semantics','scope_partition_guard',c)
    c=base();c['evidence'][0]['status']='inconclusive';c['evidence'][1]['integrity_checked']=False
    c['evidence'][3]['proof_context']='unexpected_raw'
    add('inconclusive_corrupt_context','three_factor_incompatibility',c)
    c=base();c['system_traces'][0]['response_ms']=None
    c['evidence'][0]['proof_context']='controller_clock_v3'
    add('missing_response_clock','system_to_contract_interface',c)
    c=base();c['model_counterexamples']=[{'scope':'day','validated':True,'violation':True,'same_model':True}]
    c['evidence'][0]['status']='invalid'
    add('counterexample_and_invalid','refutation_priority',c)
    return rows


def run(out):
    out=__import__('pathlib').Path(out);out.mkdir(parents=True,exist_ok=True)
    # Do not relabel generated renamings as independent semantic cases.
    cases=constructed_campaign()+single_factor_mutations()+mutations()
    grouped=[];inputs=[];details=[]
    for c in cases:
        x=gate(c);ref=oracle(c)
        # leaf requirements are unambiguous for single-branch cases with no
        # contextual conflict. Blocker set equality is checked for adversarial
        # cross-context cases too, where the reference gives a selected branch.
        blocker_match=set(x['blockers'])==ref['blockers']
        verdict_match=x['verdict']==ref['verdict']
        typ='interaction_mutation' if c['id'].startswith('I_') else ('renaming' if c['id'].startswith('R') else
            'single_factor_mutation' if c['id'].startswith('S_') else 'constructed')
        expected_alternatives={(z['branch'],tuple(z['profile']),tuple(sorted(z['blockers']))) for z in ref['branches']}
        observed_alternatives={(z['branch'],tuple(z['profile']),tuple(z['missing'])) for z in x['alternative_branches']}
        alternatives_exact=observed_alternatives==expected_alternatives if ref['verdict']=='open' else None
        row={'case_id':c['id'],'family':c['family'],'group':typ,'gate_verdict':x['verdict'],
             'independent_oracle':ref['verdict'],'verdict_correct':verdict_match,
             'blockers_exact':blocker_match,'alternative_branches_exact':alternatives_exact,'n_blockers':len(x['blockers']),
             'n_candidate_branches':len(c['branches']), 'n_scope_atoms':len(c['scope_atoms'])}
        grouped.append(row);inputs.append({k:v for k,v in c.items() if k!='expected'})
        details.append({'case_id':c['id'],'gate':x,'oracle':{
            'verdict':ref['verdict'],'blockers':sorted(ref['blockers'])}})
    write_csv(out/'a_cases.csv',grouped)
    write_jsonl(out/'a_cases_inputs.jsonl',inputs)
    write_jsonl(out/'a_explanations.jsonl',details)
    summary={'n_cases':len(grouped),'n_constructed':sum(x['group']=='constructed' for x in grouped),
             'n_renamings':sum(x['group']=='renaming' for x in grouped),
             'n_single_factor_mutations':sum(x['group']=='single_factor_mutation' for x in grouped),
             'n_new_interaction_mutations':sum(x['group']=='interaction_mutation' for x in grouped),
             'status_agreement':sum(x['verdict_correct'] for x in grouped),
             'exact_blocker_set_agreement':sum(x['blockers_exact'] for x in grouped),
             'open_cases_with_exact_alternative_branch_explanations':sum(x['alternative_branches_exact'] is True for x in grouped),
             'n_open_cases_with_alternatives_compared':sum(x['alternative_branches_exact'] is not None for x in grouped),
             'confusion':{f'{a}|{b}':sum(x['independent_oracle']==a and x['gate_verdict']==b for x in grouped)
                           for a in ('model_relative_supported','open','model_refuted')
                           for b in ('model_relative_supported','open','model_refuted')},
             'by_family':{family:{'n':sum(x['family']==family for x in grouped),
                                  'verdict_correct':sum(x['family']==family and x['verdict_correct'] for x in grouped),
                                  'blockers_exact':sum(x['family']==family and x['blockers_exact'] for x in grouped)}
                          for family in sorted({x['family'] for x in grouped})}}
    write_json(out/'a_summary.json',summary)
    if summary['status_agreement']!=len(grouped):
        failures=[r for r in grouped if not r['verdict_correct']]
        raise AssertionError(f'status mismatches: {failures[:4]}')
    return summary


def external_contract_campaign(out):
    """Externally sourced Pacti AEB ONE-STEP invariant proof obligations.

    These are not universal system proof records. Missing model-to-contract
    certificates remain explicitly open, even when LP implication is verified.
    The upstream FULL GR(1) Pacti engine was not executed in this environment.
    """
    from .pacti_model import all_checks
    from .common import write_csv,write_json
    checks={z['task']:z for z in all_checks(repeats=3)}
    external=[
        ('URG-v1','urgent','v1',('urgent_response',),()),
        ('WARN-v1','warning','v1',('warning_response',),()),
        ('CLEAR-ge20-v1','clear_d_ge20','v1',('clear_response','clear_closure_supported'),()),
        ('CLEAR-ge16-expand','clear_d_ge16','v1',('clear_response',),('clear_closure_expanded',)),
        ('URG-v2-tracking','urgent','v2',(),('urgent_vehicle_v2',)),
        ('URG-v2-stale-history','urgent','v2',(),()),
    ]
    mandatory_model=('nonvacuity_trace','total_model_link','formula_translation',
                     'causal_event_clock_interface','system_contract_correspondence')
    rows=[]
    for case_id,scope,version,positive,negative in external:
        approved=[k for k in positive if checks[k]['checked_rational_certificate']]
        countermodels=[k for k in negative if checks[k]['status']=='refuted_by_linear_witness']
        expected_not_derived=sorted(set(positive)-set(approved))
        open_proof_nodes=list(mandatory_model)+expected_not_derived
        if 'expand' in case_id:open_proof_nodes+=['clear_controller_assumption_closure']
        if 'stale' in case_id:open_proof_nodes+=['new_version_compatible_tracking_proof']
        # Restrict all claims: counterexample to an external invariant does
        # not imply refutation of the full system behavior.
        status='contract_fragment_refuted' if countermodels else 'contract_fragment_supported' if approved else 'open'
        rows.append({'case_id':case_id,'source':'pacti-org/pacti/examples/aeb_gr1_composition.py',
                     'scope':scope,'version':version,'fragment_status':status,
                     'verified_conditional_implications':approved,'refuted_fragment_targets':countermodels,
                     'mandatory_model_level_blockers':open_proof_nodes,
                     'model_relative_system_claim':'open',
                     'evidence_kind':'one_step_invariant_linear_contract_only',
                     'original_pacti_gr1_engine_executed':False,
                     'source_as_of':'2026-11-14; no immutable upstream commit resolved'})
        if status=='contract_fragment_supported' and not approved:
            raise AssertionError('cannot promote empty fragment')
        if open_proof_nodes and rows[-1]['model_relative_system_claim']!='open':
            raise AssertionError('missing system proof promoted')
    write_csv(__import__('pathlib').Path(out)/'a_external_pacti_obligations.csv',rows)
    write_json(__import__('pathlib').Path(out)/'a_external_pacti_checks.json',list(checks.values()))
    return rows

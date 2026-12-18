"""Source-locked Pacti audit and independent restricted Z3 C-API checks.

This code does NOT claim to rerun Pacti when pacti / z3py are unavailable.
The supplied upstream stdout is a different evidence origin from local Z3 checks.
A printed True is not a reusable complete GR(1) proof object.
"""
from __future__ import annotations

import ast
import ctypes
import ctypes.util
import hashlib
import importlib.metadata
import json
import platform
import shutil
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

COMMIT = '72dece07032d40d0bb2b65ca7f39096ab37a1f84'
SOURCE = 'examples/aeb_gr1_composition.py'
SOURCE_SHA256 = '0f5540e9c3d713f60bec1a6e922a850401b3f95bbb57bf3d366431671a5516be'
BUNDLE_SHA256 = '2031eacdbf3ec956a26c44545237bdad4b860c132eca92bb18b0107f64ded17e'
PRINCIPAL = [
    'initial assumption', 'external liveness', 'initial guarantee',
    'generated compatibility => documented compatibility',
    'documented compatibility => generated compatibility',
    'urgent projection', 'warning projection',
    'warning uniform upper bound', 'clear projection',
    'global nonnegative next speed', 'global next-speed upper envelope',
    'clear uniform range', 'C_V || (C_COMP / C_V) <= C_COMP',
]
SPECS = {
    'supervisor.assumptions.init': ('20 <= d', 'd <= 30', '!URG', '!WRN'),
    'supervisor.assumptions.inv': ('0 <= d', 'd <= 30', 'd <= 10 -> (URG & !WRN)',
                                    '(10 < d & d <= 15) -> (WRN & !URG)',
                                    'd > 15 -> (!URG & !WRN)'),
    'supervisor.guarantees.inv': ('(URG & !WRN) -> X(STP)', 'X(STP) -> u = 0'),
    'vehicle.assumptions.inv': ('X(STP) -> u = 0',),
    'vehicle.guarantees.inv': ('u - 1/2 <= X(v)', 'X(v) <= u + 1/2'),
}


def digest(path: Path) -> str:
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda: f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False)+'\n')


def git_head(repo: Path) -> str:
    cmd=['git', '-c',f'safe.directory={repo.resolve()}', '-C',str(repo),'rev-parse','HEAD']
    x=subprocess.run(cmd,capture_output=True,text=True,timeout=10)
    if x.returncode:raise RuntimeError('Cannot establish pinned source Git commit: '+x.stderr)
    return x.stdout.strip()


def _get_dict_field(node: ast.Dict, name: str):
    for key,value in zip(node.keys,node.values):
        if isinstance(key,ast.Constant) and key.value == name:return value
    raise AssertionError('missing key '+name)


def clauses_from_ast(source_text: str):
    """Extract exact source clause literals without running repository Python."""
    tree=ast.parse(source_text)
    clauses={}
    locations={}
    for fname,alias in [('make_supervisor','supervisor'),('make_vehicle','vehicle')]:
        f=next((x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==fname),None)
        if f is None:raise AssertionError('missing factory '+fname)
        calls=[x for x in ast.walk(f) if isinstance(x,ast.Call) and
               isinstance(x.func,ast.Attribute) and x.func.attr=='from_dict']
        if len(calls)!=1 or not calls[0].args or not isinstance(calls[0].args[0],ast.Dict):
            raise AssertionError('ambiguous factory dictionary '+fname)
        top=calls[0].args[0]
        for kind in ('assumptions','guarantees'):
            sub=_get_dict_field(top,kind)
            if not isinstance(sub,ast.Dict):raise AssertionError('invalid contract tree')
            for bucket in ('init','inv','liv'):
                val=_get_dict_field(sub,bucket)
                if not isinstance(val,ast.List):raise AssertionError('invalid bucket list')
                values=[]
                for el in val.elts:
                    try:v=ast.literal_eval(el)
                    except Exception:continue
                    if isinstance(v,str):
                        values.append(v);locations[f'{alias}.{kind}.{bucket}:{v}']=el.lineno
                clauses[f'{alias}.{kind}.{bucket}']=values
    return clauses,locations


def check_source(repo: Path) -> dict:
    repo=repo.resolve()
    head=git_head(repo)
    path=repo/SOURCE
    h=digest(path)
    if head!=COMMIT or h!=SOURCE_SHA256:
        raise AssertionError('Pacti source pin or source-byte mismatch')
    tree, locations=clauses_from_ast(path.read_text())
    for key,required in SPECS.items():
        missing=set(required)-set(tree[key])
        if missing:raise AssertionError(f'Original Pacti clauses absent at {key}: {sorted(missing)}')
    return {'origin':'supplied_pinned_git_repository',
            'git_commit_verified':head,'example_path':SOURCE,'example_sha256_verified':h,
            'transcribed_clauses':[{ 'premise_bucket':key,'formula':s,
               'source_lineno':locations[f'{key}:{s}']} for key, arr in SPECS.items() for s in arr],
            'extraction':'Python AST literals, no execution of upstream source',
            'source_is_original_Pacti_contract_not_physical_AEB':True}


def check_supplied_native_output(path: Path) -> dict:
    source=path.read_text()
    sep='VERIFIED PRINCIPAL RESULTS'
    if source.count(sep)!=1:raise AssertionError('missing or duplicate principal results')
    block=source.split(sep,1)[1].split('COMPUTATIONAL PERFORMANCE',1)[0]
    found={}
    for line in block.splitlines():
        m=re.fullmatch(r'\s*(.+?):\s*(True|False|Unknown)\s*',line)
        if m:found[m.group(1).strip()]=m.group(2)
    if set(found)!=set(PRINCIPAL):
        raise AssertionError('principal result inventory mismatch: '+str(set(PRINCIPAL)^set(found)))
    # All advertised checks must be true. One separate quotient relation is
    # explicitly *not proved*, so it must never be treated as positive evidence.
    if any(v!='True' for v in found.values()):raise AssertionError('native log reports non-success')
    if 'Q <= C_S: not proved by the finite refinement checker' not in source:
        raise AssertionError('cannot confirm unproved refinement caveat')
    if 'EXACT COMPOSITION RESULT C_COMP = C_S || C_V' not in source:
        raise AssertionError('missing native composition output')
    if 'EXACT QUOTIENT RESULT Q = C_COMP / C_V' not in source:
        raise AssertionError('missing native quotient output')
    return {'origin':'support_bundle_supplied_recorded_native_execution',
            'ran_native_Pacti_in_this_environment':False,
            'stdout_sha256':digest(path),
            'native_logged_principal_checks':found,
            'checked_true_count':len(found),
            'additional_native_refinement_not_proved':'Q <= C_S',
            'contains_composition_output':True,'contains_quotient_output':True,
            'raw_stdout_not_a_machine_checkable_full_temporal_proof_object':True,
            'reported_upstream_benchmark_times_are_static_embedded_text_not_new_measurements':True}


@dataclass(frozen=True)
class Query:
    name: str
    assertion: str
    expected: str
    interpretation: str

# Source invariants are checked in the sublanguage of QF linear-real arithmetic.
# d0, d1 are independent environmental inputs, just as in the pinned source.
# Intentional V2 mutation is NOT an original Pacti source contract.
QUERIES = [
    Query('initial_d5_impossible', '(and (<= 20 d0) (<= d0 30) (= d0 5))', 'unsat',
          'INIT clause only: d0 >= 20'),
    Query('later_d5_urgent_possible',
          '(and (<= 20 d0) (<= d0 30) (not urg0) (not wrn0) (= d0 20) '
          '(<= 0 d1) (<= d1 30) '
          '(=> (<= d1 10) (and urg1 (not wrn1))) '
          '(=> (and (< 10 d1) (<= d1 15)) (and wrn1 (not urg1))) '
          '(=> (> d1 15) (and (not urg1) (not wrn1))) '
          '(= d1 5) urg1 (not wrn1))', 'sat',
          'two-step source environment assumption envelope; no d transition constraint'),
    Query('urgent_mode_guard',
          '(and (=> (and urg0 (not wrn0)) next_stop) urg0 (not wrn0) (not next_stop))',
          'unsat','source supervisor GUARANTEE INV conditional MODE'),
    Query('stop_command_guard',
          '(and (=> next_stop (= u 0)) next_stop (not (= u 0)))',
          'unsat','source supervisor GUARANTEE INV conditional STOP'),
    Query('urgent_speed_bound_0p5',
          '(and (=> (and urg0 (not wrn0)) next_stop) '
          '(=> next_stop (= u 0)) (<= next_v (+ u (/ 1 2))) '
          'urg0 (not wrn0) (> next_v (/ 1 2)))',
          'unsat','joint source conditional modes, command and upper tracking guarantee'),
    Query('modified_vehicle_0p7_breaks_0p5',
          '(and (= u 0) (<= next_v (+ u (/ 7 10))) (> next_v (/ 1 2)) (= next_v (/ 7 10)))',
          'sat','evaluator V2 mutation, not native Pacti source'),
    Query('modified_vehicle_supports_0p7',
          '(and (= u 0) (<= next_v (+ u (/ 7 10))) (> next_v (/ 7 10)))',
          'unsat','evaluator V2 source-language mutation, independent bounded check'),
    Query('hypothetical_stop_and_not_stop_inconsistent',
          '(and next_stop (not next_stop))','unsat',
          'inconsistent candidate bundle must be rejected, never vacuously promoted'),
    Query('initial_supervisor_vehicle_assumptions_compatible',
          '(and (<= 20 d0) (<= d0 30) (= u (/ d0 10)) (<= 2 u) (<= u 3))',
          'sat','initial command d0/10 compatible with vehicle 2<=u<=3'),
]


def z3_c_library():
    name=ctypes.util.find_library('z3')
    if not name:raise RuntimeError('No local Z3 C library available; cannot recheck solver results')
    lib=ctypes.CDLL(name)
    lib.Z3_mk_config.restype=ctypes.c_void_p
    lib.Z3_mk_context.argtypes=[ctypes.c_void_p]
    lib.Z3_mk_context.restype=ctypes.c_void_p
    lib.Z3_del_context.argtypes=[ctypes.c_void_p]
    lib.Z3_del_config.argtypes=[ctypes.c_void_p]
    lib.Z3_eval_smtlib2_string.argtypes=[ctypes.c_void_p,ctypes.c_char_p]
    lib.Z3_eval_smtlib2_string.restype=ctypes.c_char_p
    lib.Z3_get_version.argtypes=[ctypes.POINTER(ctypes.c_uint)]*4
    nums=[ctypes.c_uint() for _ in range(4)]
    lib.Z3_get_version(*(ctypes.byref(x) for x in nums))
    return lib,name,'.'.join(str(x.value) for x in nums)


def solve_one(lib,query: Query):
    declarations='\n'.join(f'(declare-const {v} {ty})' for v,ty in [
        ('d0','Real'),('d1','Real'),('u','Real'),('next_v','Real'),
        ('urg0','Bool'),('wrn0','Bool'),('urg1','Bool'),('wrn1','Bool'),('next_stop','Bool')])
    smt='(set-option :produce-models true)\n(set-logic QF_LRA)\n'+declarations+\
        '\n(assert '+query.assertion+')\n(check-sat)\n'
    config=lib.Z3_mk_config(); ctx=lib.Z3_mk_context(config)
    t0=time.perf_counter_ns()
    try:
        raw=lib.Z3_eval_smtlib2_string(ctx,smt.encode()).decode(errors='replace').strip()
    finally:
        elapsed=time.perf_counter_ns()-t0
        lib.Z3_del_context(ctx);lib.Z3_del_config(config)
    first=raw.splitlines()[0] if raw else 'no_output'
    if first!=query.expected:raise AssertionError(f'Z3 {query.name} expected {query.expected}; got {raw}')
    return {'name':query.name,'expected':query.expected,'observed':first,
            'interpretation':query.interpretation,'smtlib2':smt,
            'elapsed_wall_ns':elapsed,'matched':True}


def check_independent_reachability_and_implications():
    lib,libpath,version=z3_c_library()
    cases=[solve_one(lib,q) for q in QUERIES]
    return {'origin':'NEW_LOCAL_EXECUTION','tool':'native_Z3_C_API_not_python_z3py',
            'library':libpath,'library_version':version,'query_count':len(cases),
            'matched_count':sum(x['matched'] for x in cases),
            'scope':'restricted_one_step_and_two_step_environment_assumption_envelope',
            'full_GR1_temporal_reachability_proven':False,
            'fully_physical_system_model_proven':False,'queries':cases}


def check_supplied_reachability_result(path:Path,z3_result):
    s=path.read_text()
    assert '(a) INIT-state d=5 reachable: UNSAT' in s
    assert '(b) Later-time d=5 urgent trace: SAT' in s
    assert 'd(0) = 20, d(1) = 5, URG(1) = True' in s
    observations={q['name']:q['observed'] for q in z3_result['queries']}
    assert observations['initial_d5_impossible']=='unsat'
    assert observations['later_d5_urgent_possible']=='sat'
    return {'provided_output_sha256':digest(path),'supplied_results_agree_with_new_local_Z3_C_checks':True,
            'one_step_envelope_reachability':'SAT','initial_step':'UNSAT',
            'bounded_satisfying_assignment':{'d0':'20','d1':'5','URG1':True},
            'full_temporal_model_reachability':'OPEN_not_checked'}


def check_python_native_toolchain():
    outcome={}
    for dist in ('pacti','z3-solver','scipy','sympy','numpy','matplotlib'):
        try:outcome[dist]=importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:outcome[dist]=None
    return outcome


def verify_native_source_output_match(supplied_txt:Path, newly_run_txt:Path):
    """Compare semantic principal results, not embedded static timing text."""
    sup=check_supplied_native_output(supplied_txt)
    new=check_supplied_native_output(newly_run_txt)
    if sup['native_logged_principal_checks'] != new['native_logged_principal_checks']:
        raise AssertionError('Re-executed native Pacti principal results differ')
    return {'local_native_run_matches_supplied_principal_checks':True,
            'supplied_sha256':sup['stdout_sha256'],'local_stdout_sha256':new['stdout_sha256']}


def try_native_execution(repo:Path, out:Path, requested=False, timeout_s=150):
    """Optional genuine native run, never simulated from bundled output."""
    deps=check_python_native_toolchain()
    status={'status':'not_run_without_explicit_opt_in', 'versions':deps,
            'native_Pacti_executed_locally':False}
    if not requested:return status
    if deps['pacti']!='0.4.0' or deps['z3-solver']!='5.5.0.0':
        status['status']='not_run_required_pacti_0p4p0_and_z3_5p5p0_not_installed'
        return status
    start=time.perf_counter()
    try:
        proc=subprocess.run([sys.executable,SOURCE,'--no-report'],cwd=repo,
                            capture_output=True,text=True,timeout=timeout_s,check=False)
        (out/'native_Pacti_stdout_LOCAL.txt').write_text(proc.stdout)
        (out/'native_Pacti_stderr_LOCAL.txt').write_text(proc.stderr)
        status.update(status='completed' if proc.returncode==0 else 'native_exit_nonzero',
                      native_Pacti_executed_locally=True,
                      exit_code=proc.returncode,elapsed_wall_s_new=time.perf_counter()-start)
        if proc.returncode==0:
            status.update(verify_native_source_output_match(out/'native_upstream_output_supplied.txt',
                                                           out/'native_Pacti_stdout_LOCAL.txt'))
    except subprocess.TimeoutExpired as e:
        status.update(status='native_timeout',native_Pacti_executed_locally=True,
                      elapsed_wall_s_new=time.perf_counter()-start)
    return status


def create_typed_adapter_report(source_report,recorded_native,z3_result):
    checked_names={k:'source_contract_clause_AST_checked' for k in ('MODE','STOP','TRACK')}
    checked_names.update({'RESTRICTED_COMPOSE':'independent_Z3_QF_LRA_check',
                          'RESTRICTED_NONVAC':'independent_Z3_QF_LRA_SAT_witness'})
    # Crucial: the printed Pacti success flags are traceable backend RESULTS,
    # but not a separately exported machine-checkable proof object for the
    # full temporal theorem. Do not silently admit them as a certified system
    # model correspondence, event clock, or full GR1 claim.
    return {
      'record_origin':'supplied_Pacti_native_run_stdout_and_new_independent_Z3_C_checks',
      'source_commit':source_report['git_commit_verified'],
      'native_output_sha256':recorded_native['stdout_sha256'],
      'native_source_results_logged_true':recorded_native['checked_true_count'],
      'independent_restricted_checks':z3_result['matched_count'],
      'premise_status':{
        'MODE':'source-backed conditional mode clause',
        'STOP':'source-backed conditional stop command',
        'TRACK':'source-backed conditional vehicle tracking clause',
        'NONVAC_RESTRICTED':'SAT for one-step/two-step assumption envelope only',
        'COMPOSE_RESTRICTED':'proved relative to source-mode-and-tracking assumptions',
        'COMPOSE_NATIVE':'logged native source contract composition; no standalone exported certificate',
        'LINK':'OPEN: independent total source-to-system trace inclusion not established',
        'TRANSLATE':'OPEN: physical/clock translation unavailable',
        'INTERFACE':'OPEN: complete physical event ordering and clock correspondence unverified',
        'NONVAC_FULL':'OPEN: full temporal reachable-system scope not checked',
      },
      'admitted_restricted_source_contract_lemmas':sorted(checked_names),
      'admitted_full_temporal_GR1_model_universal_proofs':0,
      'system_level_physical_claim':'OPEN',
      'full_temporal_reachability':'OPEN',
      'native_source_principal_status_not_proof_of_physical_system':True,
      'stage_results':{
          '01_native_contract_run':'supplied_execution_output_integrity_and_commit_checked',
          '02_typed_correspondence':'source_clauses_transcribed_and_verified; full_links_open',
          '03_evidence_adapter':'restricted_lemmas_checked; full_temporal_proof_objects_unadmitted',
          '04_change_lifecycle':'versioned_source_native_metadata_selectively_reassessed',
          '05_reachability':'INIT_UNSAT; later_SAT_under_assumption_envelope; full_temporal_OPEN',
          '06_system_correspondence':'OPEN'},
    }


def native_metadata_lifecycle(source_report,recorded_native,z3_result):
    """Type-and-version requalification of source run evidence; no fake re-run."""
    v1={'source_commit':source_report['git_commit_verified'],
        'source_version':'original_pinned_contract',
        'vehicle_version':'pinned_V1_tracking_half',
        'scope':'source_urgent_region',
        'provenance':'supplied_GR1_stdout:'+recorded_native['stdout_sha256']}
    states=[]
    def state(name,ctx,admitted,blocked,local_support, native_temporal=False):
        states.append({'step':name,'claim_context':ctx.copy(),
                       'admitted_source_backed_facts':sorted(admitted),
                       'missing_or_incompatible_nodes':sorted(blocked),
                       'restricted_claim_supported':local_support,
                       'native_temporal_model_claim_supported':native_temporal,
                       'physical_AEB_claim_supported':False})
    state('00_native_source_V1_checked_one_step',v1,
          ['MODE','STOP','TRACK','NONVAC_RESTRICTED','COMPOSE_RESTRICTED'],
          ['LINK_PHYSICAL','TRANSLATE_CLOCK','NONVAC_FULL','SYSTEM_CORRESPONDENCE'],True)
    v2=dict(v1,vehicle_version='evaluator_modified_V2_tracking_seven_tenths')
    state('01_vehicle_change_no_stale_tracking_promotion',v2,['MODE','STOP'],
          ['TRACK','COMPOSE_RESTRICTED','LINK','TRANSLATE','SYSTEM_CORRESPONDENCE'],False)
    state('02_V2_original_half_speed_target_refuted',v2,['MODE','STOP'],
          ['TRACK_ORIGINAL_INCOMPATIBLE','COMPOSE_0p5_REFUTED','SYSTEM_CORRESPONDENCE'],False)
    v2_relaxed=dict(v2,claim_bound='7/10')
    state('03_V2_0p7_target_checked_by_local_Z3_only',v2_relaxed,
          ['MODE','STOP','TRACK_V2_EVALUATOR','COMPOSE_0p7_LOCAL'],
          ['LINK_PHYSICAL','TRANSLATE_CLOCK','NONVAC_FULL','SYSTEM_CORRESPONDENCE'],True)
    expanded=dict(v1,scope='source_urgent_region_plus_new_unmapped_atom')
    state('04_unreviewed_scope_expansion_blocks_support',expanded,['MODE','STOP'],
          ['SCOPE_MAPPING_NEW_ATOM','TRACK_NEW_ATOM','SYSTEM_CORRESPONDENCE'],False)
    state('05_original_source_scope_restored',v1,
          ['MODE','STOP','TRACK','NONVAC_RESTRICTED','COMPOSE_RESTRICTED'],
          ['LINK_PHYSICAL','TRANSLATE_CLOCK','NONVAC_FULL','SYSTEM_CORRESPONDENCE'],True)
    return {'states':states,'state_count':len(states),
            'notes':'V2 and expansion are evaluator-created; source Pacti was not rerun for those changes; restricted support is not native temporal support',
            'all_native_temporal_claims_conservatively_open':True,
            'full_temporal_native_proofs_in_lifecycle':0}


def execute(repo:Path,support:Path,out:Path,run_native=False):
    out.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(support/'stage1_full_output.txt',out/'native_upstream_output_supplied.txt')
    shutil.copyfile(support/'stage5_reachability_result.txt',out/'reachability_output_supplied.txt')
    source=check_source(repo)
    recorded=check_supplied_native_output(support/'stage1_full_output.txt')
    solver=check_independent_reachability_and_implications()
    reach=check_supplied_reachability_result(support/'stage5_reachability_result.txt',solver)
    adapter=create_typed_adapter_report(source,recorded,solver)
    lifecycle=native_metadata_lifecycle(source,recorded,solver)
    # The source/output supplied artifacts are unchanged across reruns.
    local=try_native_execution(repo,out,requested=run_native)
    data={'run_kind':'NEW_LOCAL_VERIFICATION_OF_SUPPLIED_UPSTREAM_EXECUTION',
          'support_bundle_original_origin':'user_supplied_2026_12_07',
          'source':source,'supplied_Pacti_stdout':recorded,
          'independent_local_Z3_recheck':solver,'supplied_reachability_crosscheck':reach,
          'typed_adapter':adapter,'native_metadata_lifecycle':lifecycle,
          'local_Pacti_native_rerun':local,'environment':{'python':sys.version,'platform':platform.platform()},
          'unverified':['source-native independently exportable temporal proof objects',
                        'complete temporal reachability including liveness',
                        'physical system/verifier correspondence'],
          'all_unverified_high_claims_remain_open':True}
    write_json(out/'STUDY2_RESULTS.json',data)
    for key,val,filename in [
        ('source',source,'PINNED_SOURCE_AST_AUDIT.json'),
        ('supplied',recorded,'SUPPLIED_NATIVE_OUTPUT_AUDIT.json'),
        ('solver',solver,'LOCAL_Z3_C_API_RESULTS.json'),
        ('reach',reach,'REACHABILITY_RECHECK.json'),
        ('adapter',adapter,'TYPED_PREMISE_ADAPTER.json'),
        ('lifecycle',lifecycle,'SOURCE_VERSION_LIFECYCLE.json')]:
        write_json(out/filename,val)
    return data

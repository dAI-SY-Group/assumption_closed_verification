"""Six-stage source-native Pacti GR(1) evaluation, fail-closed when unavailable.

A running Python example is NOT itself a proof certificate. No model-universal
claim may be exported without independently checked temporal correspondence,
event/clock meaning, assumption closure and a system trace link. The existing
The one-step rational source-derived service must not be relabeled 'native'.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Optional
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import venv

COMMIT='72dece07032d40d0bb2b65ca7f39096ab37a1f84'
REPOSITORY='https://github.com/pacti-org/pacti.git'
SOURCE_REL='examples/aeb_gr1_composition.py'
SOURCE_WEB=f'https://github.com/pacti-org/pacti/blob/{COMMIT}/{SOURCE_REL}'
OPS=('composition','quotient','liveness','recomposition_refinement')


def command(args, *, cwd:Path|None=None, timeout_s=30, logfile=None):
    start=perf_counter()
    try:
        x=subprocess.run([str(z) for z in args],cwd=cwd,timeout=timeout_s,
                         text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                         env={**os.environ,'PYTHONHASHSEED':'0'})
        data={'status':'completed' if x.returncode==0 else 'failed',
              'returncode':x.returncode,'stdout':x.stdout,'stderr':x.stderr}
    except subprocess.TimeoutExpired as e:
        data={'status':'timed_out','returncode':None,
              'stdout':e.stdout.decode(errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or ''),
              'stderr':e.stderr.decode(errors='replace') if isinstance(e.stderr,bytes) else (e.stderr or '')}
    except OSError as e:
        data={'status':'execution_unavailable','returncode':None,'stdout':'','stderr':str(e)}
    data['elapsed_wall_s_new']=perf_counter()-start
    data['invocation']=[str(z) for z in args]
    data['cwd']=str(cwd) if cwd else None
    if logfile:
        Path(logfile).write_text('COMMAND: '+json.dumps(data['invocation'])+'\n'
                                 +'RETURN CODE: '+str(data['returncode'])+'\n'
                                 +'STATUS: '+data['status']+'\n\nSTDOUT:\n'+data['stdout']
                                 +'\nSTDERR:\n'+data['stderr'])
    return data


def dependency_status():
    out={}
    for module, distribution in [('pacti','pacti'),('z3','z3-solver')]:
        try: out[module]={'installed':True,'version':importlib.metadata.version(distribution)}
        except importlib.metadata.PackageNotFoundError:out[module]={'installed':False,'version':None}
    return out



def native_python_versions(python_bin:Path):
    """Check the exact native toolchain in the interpreter that will run it."""
    code=("import importlib.metadata,json;print(json.dumps({"
          "'pacti':importlib.metadata.version('pacti'),"
          "'z3-solver':importlib.metadata.version('z3-solver')}))")
    x=command([python_bin,'-c',code],timeout_s=8)
    if x['status']!='completed':
        return {'valid':False,'probe':x['stderr'][:350]}
    try:
        v=json.loads(x['stdout'].strip())
    except (ValueError,TypeError):
        return {'valid':False,'probe':'dependency version probe returned non-JSON'}
    return {'valid':v=={'pacti':'0.4.0','z3-solver':'4.16.0.0'},'observed':v,
            'expected':{'pacti':'0.4.0','z3-solver':'4.16.0.0'}}


def source_verified(repo_dir:Path):
    root=repo_dir.resolve()
    git=command(['git','rev-parse','HEAD'],cwd=root,timeout_s=8)
    if git['status']!='completed' or git['stdout'].strip()!=COMMIT:
        return {'verified':False,'reason':'HEAD not expected immutable commit','git':git}
    file=root/SOURCE_REL
    if not file.is_file():return {'verified':False,'reason':'missing original example at pinned commit'}
    raw=file.read_bytes()
    txt=raw.decode('utf-8',errors='strict')
    # This evidence is an actual upstream byte digest, only after retrieval;
    # the fixed commit is the immutable artifact identifier.
    needles={
        'supervisor_guard':'(URG & !WRN) -> X(STP)',
        'stop_command':'X(STP) -> u = 0',
        'vehicle_upper':'X(v) <= u + 1/2',
        'initial_clear_d':'20 <= d',
    }
    rows=txt.splitlines()
    clause_hits={k:[i for i,line in enumerate(rows,1) if p in line]
                 for k,p in needles.items()}
    return {'verified':all(clause_hits.values()),'git_sha':COMMIT,
            'source_sha256':sha256(raw).hexdigest(),'source_line_count':len(rows),
            'found_source_patterns':clause_hits,
            'reason':None if all(clause_hits.values()) else 'expected clauses absent: verify source/semantics'}


def write_json(path, data):
    Path(path).write_text(json.dumps(data,indent=2,sort_keys=True,default=str)+'\n')


def run_all(out:Path, *, offline=False, repo_override:Optional[Path]=None,
            native_python:Optional[Path]=None, fetch_timeout=30, run_timeout=120,
            install_dependencies=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    work=out.parent/'_native_work';work.mkdir(exist_ok=True)
    steps={}
    source={'repo_url':REPOSITORY,'source_url':SOURCE_WEB,'requested_commit':COMMIT,
            'example_relpath':SOURCE_REL,'upstream_license':'BSD-3-Clause'}
    log=out/'native_fetch.log'
    fetched=None
    # Repo override is required to be a real pinned git tree: never accept
    # arbitrary loose source files as proof of upstream identity.
    if repo_override is not None:
        source_dir=Path(repo_override)
        fetched={'status':'supplied_local_repo','stdout':'','stderr':'','returncode':0,
                 'invocation':['verified_local_repo_override'],'cwd':str(source_dir),
                 'elapsed_wall_s_new':0.0}
    elif offline:
        source_dir=work/'pacti'
        fetched={'status':'not_run_offline','returncode':None,'stdout':'','stderr':'offline mode explicitly selected',
                 'invocation':[],'cwd':None,'elapsed_wall_s_new':0.0}
    else:
        source_dir=work/'pacti'
        if not (source_dir/'.git').is_dir():
            source_dir.mkdir(exist_ok=True)
            git_init=command(['git','init','-q'],cwd=source_dir,timeout_s=10,logfile=out/'git_init.log')
            if git_init['status']=='completed':
                command(['git','remote','add','origin',REPOSITORY],cwd=source_dir,timeout_s=10,
                        logfile=out/'git_remote.log')
        fetched=command(['git','-c','http.lowSpeedLimit=1000','-c','http.lowSpeedTime=10',
                         'fetch','--depth','1','origin',COMMIT],
                        cwd=source_dir,timeout_s=fetch_timeout,logfile=log)
        if fetched['status']=='completed':
            checkout=command(['git','checkout','--detach','FETCH_HEAD'],cwd=source_dir,
                             timeout_s=10,logfile=out/'native_checkout.log')
            if checkout['status']!='completed':fetched=checkout
    if fetched['status'] in ('completed','supplied_local_repo'):
        check=source_verified(source_dir)
    else:
        check={'verified':False,'reason':'original source could not be fetched in this execution environment'}
    source.update({'fetch_status':fetched['status'],'verification':check,
                   'fetch_returncode':fetched['returncode'],
                   'fetch_stderr':fetched.get('stderr','')[:500],
                   'new_run_wall_s':fetched['elapsed_wall_s_new']})
    steps['01_upstream_reproduction']={
        'status':'blocked_external_source' if not check['verified'] else 'source_verified_not_yet_executed',
        'repo':source,
        'native_operations':{z:{'status':'NOT_EXECUTED'} for z in OPS},
    }
    deps=dependency_status()
    native=None
    attempted_install=None
    if check['verified']:
        python_bin=Path(native_python) if native_python else Path(sys.executable)
        ready=False
        preflight=native_python_versions(python_bin)
        ready=preflight['valid']
        if not ready and install_dependencies:
            # Create an isolated optional env. Never modify the frozen lifecycle
            # requirements or the user's existing interpreter environment.
            env_dir=work/'pacti_venv'
            venv.EnvBuilder(with_pip=True,system_site_packages=False).create(env_dir)
            python_bin=env_dir/'bin'/'python'
            requirements=Path(__file__).resolve().parents[2]/'requirements-pacti-pinned.txt'
            attempted_install=command([python_bin,'-m','pip','install','-r',requirements],
                                      timeout_s=120,logfile=out/'pacti_install.log')
            ready=attempted_install['status']=='completed' and native_python_versions(python_bin)['valid']
        if ready:
            native=command([python_bin,SOURCE_REL,'--no-report'],cwd=source_dir,
                           timeout_s=run_timeout,logfile=out/'native_upstream_full.log')
            steps['01_upstream_reproduction']['status']='upstream_example_executed_no_certificate_admitted' if native['status']=='completed' else native['status']
            steps['01_upstream_reproduction']['native_execution']={
                'status':native['status'],'returncode':native['returncode'],
                'native_execution_wall_s_new':native['elapsed_wall_s_new'],
                'stdout_sha256':sha256(native['stdout'].encode()).hexdigest(),
                'stderr_sha256':sha256(native['stderr'].encode()).hexdigest(),
                'native_solver_certificates_independently_validated':False,
                'note':'Exit code 0 is not a checked proof certificate',
            }
        else:
            steps['01_upstream_reproduction']['status']='blocked_dependencies'
    # Stage 2: mapping to typed premises is a specification. Only native
    # verifier-endorsed proof objects can discharge actual temporal facts.
    correspondence={
        'MODE':{'source_factory':'make_supervisor','temporal_guard':'(URG & !WRN) -> X(STP)',
                'logical_type':'conditional temporal invariant'},
        'STOP':{'source_factory':'make_supervisor','temporal_guard':'X(STP) -> u = 0',
                'logical_type':'conditional command guarantee'},
        'TRACK':{'source_factory':'make_vehicle','temporal_guard':'X(v) <= u + 1/2',
                'logical_type':'vehicle guarantee under assumption envelope'},
        'LINK':{'origin':'not in upstream source','logical_type':'total trace inclusion/meaning'},
        'TRANSLATE':{'origin':'not in upstream source','logical_type':'typed temporal formula pullback'},
        'INTERFACE':{'origin':'source command variable u; physical clock not established'},
        'NONVAC':{'origin':'must check temporal reachability from upstream initial constraints'},
        'COMPOSE':{'origin':'native composition relation needs checked certificate'},
    }
    write_json(out/'stage2_premise_map.json',correspondence)
    steps['02_typed_correspondence']={
        'status':'mapping_specified_not_fully_certified',
        'source_checked':bool(check['verified']),
        'missing_for_full_system':['temporal trace equivalence','event ordering','clock mapping',
                                   'complete model inclusion','reachability from INIT'],
        'temporal_premises_admitted':[],
        'mapping':correspondence,
    }
    steps['03_native_evidence_adapter']={
        'status':'fail_closed_missing_independently_checkable_native_certificate',
        'required_fields':['upstream git commit','source sha256','contract fingerprint',
                           'native property formula','assumption context','scope/version',
                           'backend invocation','proof or checked counterexample','typed node',
                           'model/trace interpretation'],
        'reported_native_execution_success':bool(native and native['status']=='completed'),
        'admitted_native_temporal_proofs':0,
        'do_not_admit_solver_success_flag_alone':True,
    }
    steps['04_live_lifecycle_changes']={
        'status':'not_run_with_native_proof_artifacts',
        'existing_separate_local_fixture':'src/lifecycle/chain_run.py',
        'claim_admissibility':'OPEN',
    }
    steps['05_urgent_d5_reachability']={
        'status':'UNKNOWN_temporal_reachability_not_executed',
        'full_temporal_query':f'EXISTS temporal trace satisfying original pinned system, INIT(d>=20), some k>0 with d(k)=5',
        'native_witness_exists':None,
    }
    steps['06_system_trace_correspondence']={
        'status':'OPEN_unverified',
        'required':['total map from system traces to verifier traces',
                    'formula/trigger preservation','clock/event correspondence',
                    'compatible model/version/scope assumptions'],
        'physical_AEB_claim_supported':False,
    }
    outdata={
        'study':'native_pacti_GR1_followup','run_kind':'NEW_RUN',
        'created_utc_new_run':datetime.now(timezone.utc).isoformat(),
        'python':sys.version,'platform':platform.platform(),
        'repository':REPOSITORY,'pinned_commit':COMMIT,
        'native_deps_current_python':deps,
        'dependency_install_attempt':attempted_install,
        'stages':steps,'full_source_native_execution_success':bool(native and native['status']=='completed'),
        'full_GR1_contract_proof_admitted':False,
        'requirements_file':'followup/requirements-pacti-pinned.txt',
    }
    write_json(out/'study2_six_stages.json',outdata)
    write_json(out/'study2_source_lock.json',source)
    write_json(out/'study2_invocation_and_environment.json',{
        'environment':outdata['platform'],'python':outdata['python'],
        'commands':{'fetch':f'git fetch --depth 1 origin {COMMIT}',
                    'example':'python examples/aeb_gr1_composition.py --no-report'},
        'fetch':fetched,'native':native,
        'dependency_install':attempted_install,
    })
    return outdata


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',required=True)
    p.add_argument('--offline',action='store_true')
    p.add_argument('--repo-dir')
    p.add_argument('--native-python')
    p.add_argument('--install-native-dependencies',action='store_true')
    p.add_argument('--fetch-timeout',type=int,default=30)
    p.add_argument('--run-timeout',type=int,default=120)
    a=p.parse_args()
    d=run_all(Path(a.out),offline=a.offline,
              repo_override=Path(a.repo_dir) if a.repo_dir else None,
              native_python=Path(a.native_python) if a.native_python else None,
              fetch_timeout=a.fetch_timeout,run_timeout=a.run_timeout,
              install_dependencies=a.install_native_dependencies)
    for k,v in d['stages'].items():print(k,':',v['status'])

"""Actual measured small finite-contract LP backend calls (NOT engineer hours).

For each selected edge-target proof, a standalone HiGHS linear program
maximizes the modeled edge delay given the finite hidden model's stage bound.
This is intentionally a small independent resource microbenchmark. It does
not make external Pacti/Lean verification or actual AEB timing claims.
"""
from __future__ import annotations
from statistics import median
from time import perf_counter
import platform
from exp_c.service import HiddenService


def measure_solver(cases,seed=20261113,limit=80,repeats=3):
    try:
        from scipy.optimize import linprog
        import scipy
    except ImportError:
        return [],{'status':'not_executed','reason':'SciPy not installed'}
    rows=[]
    for c in cases:
        service=HiddenService(c,seed=seed)
        for a in c['actions']:
            if a['kind']!='bound':continue
            if len(rows)>=limit:break
            atoms=[cell for cell in a['scope_atoms'] if cell in service.world]
            if not atoms:continue
            upper=max(service.world[cell][a['edge']] for cell in atoms)
            samples=[];success=None
            for _ in range(repeats):
                t=perf_counter()
                answer=linprog(c=[-1.0],bounds=[(0.0,float(upper))],method='highs')
                samples.append(perf_counter()-t)
                if not answer.success:raise RuntimeError(answer.message)
                success=(-answer.fun<=a['bound_ms']+1e-10)
            rows.append({'case_id':c['id'],'action_id':a['id'],'proof_target_bound_ms':a['bound_ms'],
                         'independent_model_max_ms':upper,'model_property_valid':bool(success),
                         'median_measured_solver_wall_s':median(samples),
                         'min_measured_solver_wall_s':min(samples),
                         'max_measured_solver_wall_s':max(samples),
                         'n_solver_runs':repeats,'backend':'SciPy_HiGHS_single_variable_LP',
                         'note':'Finite rectangular model only; no proof of deployed behavior'})
        if len(rows)>=limit:break
    return rows,{'status':'executed','measured_tasks':len(rows),'repeats':repeats,
                 'python':platform.python_version(),'scipy_version':scipy.__version__,
                 'cost_type':'observed solver wall time, NOT assigned verification cost'}

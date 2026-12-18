"""Faithful *restricted* invariant implication checks for upstream Pacti AEB.

This is a transparent translation, not a reimplementation of Pacti's full
GR(1) algebra. Original source clauses are archived separately with URLs and
line numbers. Numerical HiGHS checks are backed by exact rational linear
combination certificates (Farkas implications) for positive findings.
"""
from __future__ import annotations
from fractions import Fraction as F
from time import perf_counter, process_time
import statistics
from scipy.optimize import linprog
from .common import digest

# Rows are a_d*d + a_u*u + a_v*next_v <= b, with EXACT rationals.
ROWS = {
    'd_min':          ((-1,0,0), '0'),
    'd_max':          (( 1,0,0), '30'),
    'u_min':          ((0,-1,0), '0'),
    'u_max':          ((0, 1,0), '6'),
    'u_road':         (('-1/5',1,0), '0'),
    'vehicle_upper':  ((0,-1,1), '1/2'),
    'vehicle_lower':  ((0,1,-1), '1/2'),
    'urgent_stop_u':  ((0,1,0), '0'),
    'clear_move_u':   (('1/10',-1,0), '0'),
    'd_ge_20':        ((-1,0,0), '-20'),
    'd_ge_16':        ((-1,0,0), '-16'),
    'vehicle_min_u':  ((0,-1,0), '-2'),
    'vehicle_upper_v2': ((0,-1,1), '7/10'),
}

# The first three cases are the original AEB candidate upper/lower envelopes;
# fourth checks the composed clear-road assumption derived by upstream Pacti.
# The v2 case is a deliberately declared model mutation, not upstream data.
TASKS = {
    'urgent_response': {
        'region':'urgent','rows':['d_min','d_max','u_min','u_max','u_road','urgent_stop_u','vehicle_upper'],
        'target': ((0,0,1),'1/2'),
        'farkas':{'urgent_stop_u':'1','vehicle_upper':'1'},
        'source':'Pacti supervisor/vehicle invariants; emergency-stop next-speed envelope'},
    'warning_response': {
        'region':'warning','rows':['d_min','d_max','u_min','u_max','u_road','vehicle_upper'],
        'target': (('-1/5',0,1),'1/2'),
        'farkas':{'u_road':'1','vehicle_upper':'1'},
        'source':'Pacti supervisor/vehicle invariants; warning next-speed envelope'},
    'clear_response': {
        'region':'clear_compatible','rows':['d_min','d_max','u_min','u_max','u_road','clear_move_u','vehicle_lower','d_ge_20'],
        'target': (('1/10',0,-1),'1/2'),
        'farkas':{'clear_move_u':'1','vehicle_lower':'1'},
        'source':'Pacti supervisor/vehicle invariants; clear next-speed lower envelope'},
    'clear_closure_supported': {
        'region':'clear_compatible','rows':['d_min','d_max','u_min','u_max','u_road','clear_move_u','d_ge_20'],
        'target': ((0,-1,0),'-2'),
        'farkas':{'clear_move_u':'1','d_ge_20':'1/10'},
        'source':'Pacti clear-road compatibility observation d >= 20'},
    'clear_closure_expanded': {
        'region':'clear_expanded','rows':['d_min','d_max','u_min','u_max','u_road','clear_move_u','d_ge_16'],
        'target': ((0,-1,0),'-2'), 'farkas':None,
        'source':'EVALUATOR mutation: expand clear scope to d >= 16; closure need not hold'},
    'urgent_vehicle_v2': {
        'region':'urgent','rows':['d_min','d_max','u_min','u_max','u_road','urgent_stop_u','vehicle_upper_v2'],
        'target': ((0,0,1),'1/2'), 'farkas':None,
        'source':'EVALUATOR mutation: vehicle tracking error raised from 0.5 to 0.7'},
}

def frac(x):return F(str(x))
def row(name):
    a,b=ROWS[name];return tuple(frac(v) for v in a),frac(b)
def target(spec):return tuple(frac(v) for v in spec[0]),frac(spec[1])

def exact_farkas(task):
    """Check rational nonnegative multipliers establish the desired <= row."""
    spec=TASKS[task];weights=spec.get('farkas')
    if not weights:return False
    if any(name not in spec['rows'] or frac(w)<0 for name,w in weights.items()):return False
    c,rhs=target(spec['target']);left=[F(0)]*3;cap=F(0)
    for name,w in weights.items():
        a,b=row(name);cap+=frac(w)*b
        for i in range(3):left[i]+=frac(w)*a[i]
    return tuple(left)==c and cap<=rhs

# Independent exact rational countermodels for the two mutation targets.
# These are witnesses in the archived source-derived one-step polytope, not
# observations from a vehicle or complete GR(1) trace.
KNOWN_COUNTERMODELS={
    'clear_closure_expanded': ('16','8/5','0'),
    'urgent_vehicle_v2': ('0','0','7/10'),
}

def exact_countermodel(task):
    if task not in KNOWN_COUNTERMODELS:return None
    spec=TASKS[task];values=tuple(frac(x) for x in KNOWN_COUNTERMODELS[task])
    for name in spec['rows']:
        a,b=row(name)
        if sum(x*y for x,y in zip(a,values))>b:
            return None
    c,b=target(spec['target'])
    if sum(x*y for x,y in zip(c,values))<=b:return None
    return {'d':str(values[0]),'u':str(values[1]),'v_next':str(values[2]),
            'verified_exactly_over_all_transcribed_rows':True}

def _solve(A,b,c):
    # Input bounds free; all physical bounds explicitly represented in rows.
    return linprog(c,A_ub=A,b_ub=b,bounds=[(None,None)]*3,method='highs',options={'presolve':True})

def check_implication(task,repeats=5):
    spec=TASKS[task]
    A=[row(z)[0] for z in spec['rows']]
    b=[row(z)[1] for z in spec['rows']]
    c,rhs=target(spec['target'])
    rows_float=[[float(v) for v in a] for a in A];b_float=[float(x) for x in b]
    # Explicit nonvacuity check prior to implication.
    feasible=_solve(rows_float,b_float,[0.,0.,0.])
    if feasible.status!=0:
        return {'task':task,'status':'solver_unknown' if feasible.status!=2 else 'inapplicable_empty_scope',
                'solver_status':int(feasible.status),'source':spec['source']}
    outcomes=[]
    for _ in range(max(1,repeats)):
        start_wall=perf_counter();start_cpu=process_time()
        sol=_solve(rows_float,b_float,[-float(x) for x in c])
        outcomes.append((sol,perf_counter()-start_wall,process_time()-start_cpu))
    sol=outcomes[-1][0]
    best=max(0.,float(-sol.fun-float(rhs))) if sol.status==0 else None
    cert=exact_farkas(task)
    rational_witness=exact_countermodel(task)
    if sol.status!=0:status='solver_unknown'
    elif best>1e-7:status='refuted_by_linear_witness' if rational_witness else 'numerical_only_refutation_unchecked'
    elif cert:status='checked_exact_rational_implication'
    else:status='numerical_only_unadmitted'
    return {'task':task,'region':spec['region'],'status':status,
        'source':spec['source'],'solver':'scipy.optimize.linprog / HiGHS',
        'solver_status':int(sol.status),'checked_rational_certificate':cert,
        'counterexample':{'d':float(sol.x[0]),'u':float(sol.x[1]),'v_next':float(sol.x[2])} if status=='refuted_by_linear_witness' else None,
        'exact_rational_counterexample':rational_witness,
        'checked_rational_counterexample':status=='refuted_by_linear_witness' and rational_witness is not None,
        'max_constraint_violation':best,
        'median_solver_wall_s':statistics.median(x[1] for x in outcomes),
        'median_solver_cpu_s':statistics.median(x[2] for x in outcomes),
        'repeat_wall_s':[round(x[1],8) for x in outcomes],
        'source_constraints_sha256':digest({'A':[[str(x) for x in a] for a in A],'b':[str(x) for x in b],
                                           'target':[list(map(str,c)),str(rhs)]}),
        'scope_semantics':'source invariant, one-step, real-valued linear overapproximation',
        'quantifier':'universal over this restricted nonempty LP region only',
        'model_warning':'Not a full GR(1) or physical AEB safety proof.'}

def all_checks(repeats=5):
    return [check_implication(t,repeats=repeats) for t in TASKS]

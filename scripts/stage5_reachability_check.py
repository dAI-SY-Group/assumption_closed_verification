"""Stage 5 reachability check: is a later urgent-mode d=5 trace consistent
with the pinned Pacti example's assumption envelope, starting from the
INIT assumption d >= 20?

The check is derived directly from the contract text printed by
examples/aeb_gr1_composition.py at commit 72dece07:
  - INIT assumption: 20 <= d, d <= 30, not URG, not WRN
  - INV assumption: always 0 <= d <= 30; d <= 10 -> (URG & !WRN);
    10 < d <= 15 -> (WRN & !URG); d > 15 -> (!URG & !WRN)

Two sub-questions are answered separately:
  (a) INIT-state reachability: can d = 5 hold at time zero? (No: UNSAT.)
  (b) Later-time reachability: can d = 5 hold at a later step, consistent
      with all assumption invariants? (Yes: SAT with an explicit witness.)

Note: this resolves the reachability question for the restricted one-step
fragment used in the manuscript. It is not a claim about the complete
temporal model or about physical AEB behavior.
"""
import z3

def check():
    d0, d1 = z3.Reals('d0 d1')
    URG0, WRN0 = z3.Bools('URG0 WRN0')
    URG1, WRN1 = z3.Bools('URG1 WRN1')

    # (a) INIT-state reachability
    s_a = z3.Solver()
    s_a.add(d0 == 5)                     # target at time zero
    s_a.add(d0 >= 20, d0 <= 30)          # INIT assumption
    s_a.add(z3.Not(URG0), z3.Not(WRN0))  # INIT assumption
    a_sat = s_a.check() == z3.sat

    # (b) Later-time reachability (one-step fragment)
    s_b = z3.Solver()
    # step 0: INIT assumptions
    s_b.add(d0 >= 20, d0 <= 30, z3.Not(URG0), z3.Not(WRN0))
    s_b.add(z3.Implies(d0 > 15, z3.And(z3.Not(URG0), z3.Not(WRN0))))
    # step 1: invariant assumptions
    s_b.add(d1 >= 0, d1 <= 30)
    s_b.add(z3.Implies(d1 <= 10, z3.And(URG1, z3.Not(WRN1))))
    s_b.add(z3.Implies(z3.And(d1 > 10, d1 <= 15), z3.And(WRN1, z3.Not(URG1))))
    s_b.add(z3.Implies(d1 > 15, z3.And(z3.Not(URG1), z3.Not(WRN1))))
    # target: urgent mode at step 1 with d = 5
    s_b.add(d1 == 5, URG1, z3.Not(WRN1))
    b_sat = s_b.check() == z3.sat
    witness = None
    if b_sat:
        m = s_b.model()
        witness = f"d(0) = {m.eval(d0)}, d(1) = {m.eval(d1)}, URG(1) = {m.eval(URG1)}"
    return a_sat, b_sat, witness

if __name__ == '__main__':
    a_sat, b_sat, witness = check()
    print("(a) INIT-state d=5 reachable:", "SAT" if a_sat else "UNSAT")
    print("(b) Later-time d=5 urgent trace:", "SAT" if b_sat else "UNSAT")
    if witness:
        print("witness:", witness)

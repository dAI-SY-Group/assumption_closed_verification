# Evaluation Source — Assumption-Closed Verification Planning

Standalone, self-contained evaluation package for the paper
*Assumption-Closed Verification Planning with Scope-Aware Evidence Reuse*.
It reproduces all reported experiments (A, B, C), the three-arm
change-policy study, and the native Pacti GR(1) audit.

## Prerequisites

- Linux, Python 3.11+
- Z3 C shared library (`libz3.so`) on the library path
  (installed automatically as a Python wheel via `z3-solver`,
  but the *C shared library* must be findable; on Debian/Ubuntu:
  `apt install libz3-dev` or point `LD_LIBRARY_PATH` at the wheel's
  `lib` directory)

The pinned Pacti dependency (`pacti==0.4.0`) requires the exact
version pinned in `requirements.txt`.

## Cloning (includes the pinned Pacti submodule)

```bash
git clone --recurse-submodules <this-repo-url> evaluation
cd evaluation
```

If you cloned without `--recurse-submodules`:

```bash
git submodule update --init
```

The submodule `third_party/pacti` is pinned at commit
`72dece07032d40d0bb2b65ca7f39096ab37a1f84`. Do not update it.

## Running the evaluation

```bash
bash scripts/run_all.sh
```

This runs, in order:

1. **Upstream verification** — checks `third_party/pacti` is at the
   pinned commit and the AEB example file matches its pinned SHA-256.
2. **Native Pacti GR(1) run** — executes the pinned upstream example
   (`examples/aeb_gr1_composition.py --no-report`) and captures stdout.
3. **Reachability check** — Z3 query derived from the pinned contract
   text (INIT-state unsat, later-time urgent-mode sat with witness).
4. **Experiment A** — the 216-case typed-calculus campaign.
5. **Experiment A (scaling)** — the typed multi-axis scaling campaign
   (24 configurations, 23 completed, one right-censored).
6. **Experiment B** — the 360 synthetic finite-test episodes.
7. **Experiment C** — four planning policies on both cohorts.
8. **Lifecycle diagnostics, 14-state chain, and native audit** — the
   source-derived lifecycle with its 14 checkpoints, then the native
   Pacti audit: the 13 principal-result flags from step 2 are checked
   plus the one explicitly-not-proved refinement, and the nine
   restricted satisfiability/unsatisfiability checks are re-executed
   independently through the native Z3 C API. Finally, the three-arm
   change-policy study runs.
9. **Unified test suite** — all tests in `tests/`.

All outputs land in `results/`. The evaluation writes only into
`results/` and `/tmp`.

## Reproducing individual experiments

| Experiment | Command |
|---|---|
| A (216 cases, typed calculus) | `python scripts/run_exp_a.py` |
| A (typed multi-axis scaling) | `python scripts/run_exp_a_typed_multiaxis.py` |
| B (360 episodes, finite-test evidence) | `python scripts/run_exp_b.py` |
| C (four policies, both cohorts) | `python scripts/run_exp_c.py` |
| Three-arm change-policy study | `python scripts/run_exp_three_arm.py` |
| Native Pacti audit (Z3 C-API rechecks) | `python scripts/run_native_audit.py` |
| Reachability check (Z3, from pinned contract text) | `python scripts/stage5_reachability_check.py` |

(Individual entry points may require environment variables or
explicit output paths; `scripts/run_all.sh` sets these.)

## Directory layout

```
third_party/pacti/   ← pinned upstream (git submodule)
src/                 evaluation code (exp_a, exp_c, experiments, lifecycle, three_arm, native_audit)
tests/               all tests
data/                input data (b1 episodes, evidence records, external Pacti fragments)
scripts/             run_all.sh, per-experiment drivers, verify_upstream.py
results/             generated output (created on first run)
```

## License

The `third_party/pacti` submodule is
licensed under BSD-3-Clause by its authors; see
`third_party/pacti/LICENSE`.

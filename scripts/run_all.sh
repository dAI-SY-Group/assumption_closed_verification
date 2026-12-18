#!/usr/bin/env bash
# End-to-end evaluation. All outputs land in results/.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
OUT="$ROOT/results"
PACTI="$ROOT/third_party/pacti"
mkdir -p "$OUT" "$OUT/support"

export PYTHONPATH="$ROOT/src:${PYTHONPATH:+:$PYTHONPATH}"
export PACTI_REPO="$PACTI"
export PACTI_SUPPORT_DIR="$OUT/support"

# Make libz3.so from the z3-solver wheel discoverable by the Z3 C API.
Z3_LIB="$("$PY" -c "import sysconfig,pathlib;print(pathlib.Path(sysconfig.get_paths()['purelib'])/'z3'/'lib')")"
export LD_LIBRARY_PATH="$Z3_LIB${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

echo '[1/9] Verify pinned upstream Pacti source'
"$PY" "$ROOT/scripts/verify_upstream.py"

echo '[2/9] Native Pacti GR(1) run (pinned example)'
"$PY" "$PACTI/examples/aeb_gr1_composition.py" --no-report \
    > "$OUT/support/stage1_full_output.txt"

echo '[3/9] Reachability check (Z3, derived from pinned contract text)'
"$PY" "$ROOT/scripts/stage5_reachability_check.py" \
    > "$OUT/support/stage5_reachability_result.txt"

echo '[4/9] Experiment A: 216-case typed-calculus campaign'
"$PY" "$ROOT/scripts/run_exp_a.py" "$OUT/A"

echo '[5/9] Experiment A: typed multi-axis scaling campaign'
"$PY" "$ROOT/scripts/run_exp_a_typed_multiaxis.py" "$OUT/A/typed_multiaxis"

echo '[6/9] Experiment B: 360 synthetic finite-test episodes'
"$PY" "$ROOT/scripts/run_exp_b.py" "$OUT/B"

echo '[7/9] Experiment C: four policies on both cohorts'
"$PY" "$ROOT/scripts/run_exp_c.py" "$OUT/C"

echo '[8/9] lifecycle diagnostics and 14-state chain'
"$PY" -m lifecycle.a_diagnostics "$OUT/A"
"$PY" -m lifecycle.chain_run "$OUT/A"

"$PY" "$ROOT/scripts/run_native_audit.py"
"$PY" "$ROOT/scripts/run_exp_three_arm.py" "$OUT/three_arm"

echo '[9/9] Unified test suite'
"$PY" -m pytest -q "$ROOT/tests"

echo "SUCCESS — all outputs in $OUT"

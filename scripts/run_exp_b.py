"""Experiment B driver: 360 synthetic finite-test episodes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from experiments.exp_b import run  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "B"
s = run(OUT)
assert s["n_b1_synthetic_records"] == 360 and s["n_mutations"] == 19
assert s["n_exact_rational_implications"] == 4 and s["n_refuted_by_lp_witness"] == 2
print(f"B: {s['n_b1_synthetic_records']} records, {s['n_mutations']} faults")

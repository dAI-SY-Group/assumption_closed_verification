"""Typed multi-axis scaling campaign (produces scaling_multiaxis.csv)."""
import sys
from pathlib import Path

# Python >=3.14 defaults to the 'forkserver' start method on Linux; the
# scaling campaign's worker processes fail its handshake. Restore the
# 'fork' method used by the original reference runs (Python 3.13).
import multiprocessing  # noqa: E402

if multiprocessing.get_start_method() != "fork":
    multiprocessing.set_start_method("fork", force=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from exp_a.typed_inference.runner import run  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "A" / "typed_multiaxis"
r = run(OUT, skip_scaling=False)
print(f"typed_multiaxis: {r.get('n_cases', '?')} cases")

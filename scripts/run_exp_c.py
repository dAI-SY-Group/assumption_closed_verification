"""Experiment C driver: four policies on both cohorts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from experiments.exp_c import run  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "C"
s = run(OUT)
assert s["primary_legacy_cases"] == 264 and s["primary_typed_cases"] == 48
print(f"C: legacy 264 + typed 48, four policies complete")

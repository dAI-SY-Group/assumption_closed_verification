"""Experiment A driver: 216-case typed-calculus campaign + external Pacti fragments."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from experiments.exp_a import run, external_contract_campaign  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "A"
r = run(OUT)
e = external_contract_campaign(OUT)
assert r["n_cases"] == 216 and r["status_agreement"] == 216
assert len(e) == 6 and all(x["model_relative_system_claim"] == "open" for x in e)
print(f"A: {r['n_cases']} cases, 216/216 agreement, {len(e)} external fragments")

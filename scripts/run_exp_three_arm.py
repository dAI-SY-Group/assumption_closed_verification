"""Three-arm change-policy study."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from three_arm.study1 import run_all  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "three_arm"
meta = run_all(OUT)
print(f"three_arm: {meta['episodes']} episodes, {meta['paired_arm_rows']} arm-rows")

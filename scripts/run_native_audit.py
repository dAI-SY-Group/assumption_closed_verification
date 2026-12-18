"""Run the native Pacti audit against the locally generated support outputs."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from native_audit.audit import execute  # noqa: E402

REPO = ROOT / "third_party" / "pacti"
SUPPORT = ROOT / "results" / "support"
OUT = ROOT / "results" / "native_audit"
execute(REPO, SUPPORT, OUT)

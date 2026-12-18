"""Verify the pinned upstream Pacti source before executing it.

Checks:
  1. third_party/pacti is a git checkout at the pinned commit
  2. examples/aeb_gr1_composition.py matches the pinned SHA-256
Fails closed if either check does not pass.
"""
from __future__ import annotations
import hashlib
import subprocess
from pathlib import Path

PINNED_COMMIT = "72dece07032d40d0bb2b65ca7f39096ab37a1f84"
PINNED_EXAMPLE_SHA256 = (
    "0f5540e9c3d713f60bec1a6e922a850401b3f95bbb57bf3d366431671a5516be"
)
EXAMPLE = "examples/aeb_gr1_composition.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    repo = root / "third_party" / "pacti"
    if not (repo / ".git").exists():
        raise SystemExit(
            "Pacti submodule not initialized. "
            "Run: git submodule update --init"
        )
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo, capture_output=True, text=True, check=True,
    ).stdout.strip()
    if head != PINNED_COMMIT:
        raise SystemExit(
            f"Pacti submodule at {head}, expected {PINNED_COMMIT}. "
            "Do not update the submodule."
        )
    example = repo / EXAMPLE
    actual = sha256(example)
    if actual != PINNED_EXAMPLE_SHA256:
        raise SystemExit(
            f"{EXAMPLE} SHA-256 mismatch.\n"
            f"  expected: {PINNED_EXAMPLE_SHA256}\n"
            f"  actual:   {actual}"
        )
    print(f"PASS: Pacti at pinned commit {PINNED_COMMIT[:10]}…, "
          f"example SHA-256 verified")


if __name__ == "__main__":
    main()

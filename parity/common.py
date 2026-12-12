"""Paths and helpers shared by the parity scripts. Python side only; stdlib."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PARITY = Path(__file__).resolve().parent
REPO = PARITY.parent
FREEHAND = Path(os.environ.get("FREEHAND_UPSTREAM", REPO.parent / "freehand")).resolve()
PINNED = "67a9683"
SRC = FREEHAND / "src"
RUNTIME = SRC / "freehand" / "runtime"
TESTS = FREEHAND / "tests"
GOLDEN = PARITY / "golden"
LOGS = PARITY / "logs"
VENV_PY = PARITY / ".venv" / "bin" / "python"


def upstream_head() -> str:
    return subprocess.run(["git", "-C", str(FREEHAND), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def check_pin() -> None:
    head = upstream_head()
    if not head.startswith(PINNED):
        sys.exit(f"upstream freehand is at {head[:7] or '?'}, expected pinned {PINNED}; refusing to build the oracle")


def setup_paths() -> None:
    """Make the pinned Python runtime and Freehand's test helpers importable, without writing bytecode there."""
    sys.dont_write_bytecode = True
    for p in (str(SRC), str(TESTS)):
        if p not in sys.path:
            sys.path.insert(0, p)

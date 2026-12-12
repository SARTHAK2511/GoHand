#!/usr/bin/env python3
"""Differential runner: the same scripted session through the Python runtime and the Go binary.

    parity/.venv/bin/python parity/diff/run_diff.py --go-bin bin/gohand [--session NAME ...]
    parity/.venv/bin/python parity/diff/run_diff.py --stub            # Python on both sides (plumbing/self-check)

Each session (parity/diff/sessions/*.py, see README.md) runs in a fresh dir against a fresh fake server, once per
side. Compared byte-for-byte after normalising only UUIDs, timestamps, durations and paths (diffkit.normalise):
every HTTP request, transcript.json, .state/meta.json, log/*, work files, exit code. Results go to
parity/logs/diff/results.json (read by parity/status.py); per-session diffs to parity/logs/diff/<name>/diff.txt.
Exit status is non-zero if any session differs.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import pkgutil
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diffkit  # noqa: E402
import sessions as sessions_pkg  # noqa: E402


def discover() -> dict:
    out = {}
    for m in pkgutil.iter_modules(sessions_pkg.__path__):
        mod = importlib.import_module(f"sessions.{m.name}")
        for s in getattr(mod, "SESSIONS", [getattr(mod, "SESSION", None)]):
            if s is not None:
                out[s.name] = s
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go-bin", default=os.environ.get("GOHAND_BIN"))
    ap.add_argument("--stub", action="store_true", help="run Python on both sides")
    ap.add_argument("--session", action="append", help="only these sessions (repeatable)")
    ap.add_argument("--out", default=str(diffkit.common.LOGS / "diff"))
    args = ap.parse_args()
    if not args.stub and not (args.go_bin and Path(args.go_bin).exists()):
        print(f"no Go binary at {args.go_bin!r}: build it (make build) or pass --stub", file=sys.stderr)
        return 2
    sessions = discover()
    names = args.session or sorted(sessions)
    out = Path(args.out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    results = []
    for n in names:
        work = out / n
        work.mkdir()
        tmp = Path(tempfile.mkdtemp(prefix="bh-diff-"))
        try:
            r = diffkit.run_pair(sessions[n], tmp, args.go_bin, args.stub)
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "diff": f"runner error: {type(e).__name__}: {e}", "artifacts": []}
        finally:
            for side in ("python", "go"):
                a = tmp / f"{side}.artifacts.json"
                if a.exists():
                    shutil.copy(a, work / a.name)
            shutil.rmtree(tmp, ignore_errors=True)
        (work / "diff.txt").write_text(r["diff"])
        results.append({"name": n, "ok": r["ok"], "diff": str((work / "diff.txt").relative_to(diffkit.common.REPO))})
        print(("ok   " if r["ok"] else "FAIL ") + n)
    (out / "results.json").write_text(json.dumps({"stub": args.stub, "results": results}, indent=1))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

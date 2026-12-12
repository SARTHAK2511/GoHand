#!/usr/bin/env python3
"""Write parity/STATUS.md from the logs `make parity` produced; exit 1 on any failure or missing layer.

Layers: (1) go test (golden vectors + unit tests), (2) differential sessions, (3) Freehand runtime tests on Go.
Heavy output stays in parity/logs/; STATUS.md keeps counts and failing case names only.
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import common

MAX_LISTED = 60


def go_layer():
    p = common.LOGS / "go_test.json"
    if not p.exists():
        return None
    status, outputs, pkg_fail = {}, {}, []
    for line in p.read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        pkg, test, act = e.get("Package", ""), e.get("Test"), e.get("Action")
        if test:
            key = f"{pkg}.{test}"
            if act in ("pass", "fail", "skip"):
                status[key] = act
            elif act == "output":
                outputs.setdefault(key, []).append(e.get("Output", ""))
        elif act == "fail":
            pkg_fail.append(pkg)
    failed = sorted(k for k, v in status.items() if v == "fail")
    # a package that failed without a failing test (build error, panic) counts as one failure
    extra = [f"{p} (package failed: build error or panic; see parity/logs/go_test.json)" for p in pkg_fail
             if not any(k.startswith(p + ".") for k in failed)]
    return {"pass": sum(v == "pass" for v in status.values()), "fail": len(failed) + len(extra),
            "skip": sum(v == "skip" for v in status.values()), "failing": failed + extra}


def diff_layer():
    p = common.LOGS / "diff" / "results.json"
    if not p.exists():
        return None
    doc = json.loads(p.read_text())
    res = doc["results"]
    failing = [f"{r['name']} -> {r['diff']}" for r in res if not r["ok"]]
    return {"pass": len(res) - len(failing), "fail": len(failing), "skip": 0, "failing": failing,
            "note": "STUB MODE (python on both sides)" if doc.get("stub") else ""}


def runtime_layer():
    p = common.LOGS / "runtime_tests.xml"
    if not p.exists():
        return None
    root = ET.parse(p).getroot()
    pas = fail = skip = 0
    failing, scoped_skips = [], 0
    for tc in root.iter("testcase"):
        name = f"{tc.get('classname')}::{tc.get('name')}"
        if tc.find("failure") is not None or tc.find("error") is not None:
            fail += 1
            failing.append(name)
        elif (sk := tc.find("skipped")) is not None:
            skip += 1
            if "in-process" not in (sk.get("message") or "") and "not applicable to the binary" not in (sk.get("message") or ""):
                scoped_skips += 1
        else:
            pas += 1
    return {"pass": pas, "fail": fail, "skip": skip, "failing": failing,
            "note": f"{skip} skipped (in-process tests, see parity/runtime_tests/runtime_target.py)"}


def main() -> int:
    layers = [("go test (golden vectors + unit)", go_layer()), ("differential sessions", diff_layer()),
              ("Freehand runtime tests on Go", runtime_layer())]
    ok = True
    out = ["# parity status", "", "Written by `make parity` (parity/status.py). Do not edit.", "",
           "| layer | pass | fail | skip |", "|---|---|---|---|"]
    for name, r in layers:
        if r is None:
            out.append(f"| {name} | - | MISSING | - |")
            ok = False
        else:
            out.append(f"| {name} | {r['pass']} | {r['fail']} | {r['skip']} |")
            ok = ok and r["fail"] == 0 and r["pass"] > 0
    for name, r in layers:
        if r is None:
            out += ["", f"## {name}", "", "No result log: this layer did not run (see parity/logs/)."]
        elif r["fail"] or r.get("note"):
            out += ["", f"## {name}", ""]
            if r.get("note"):
                out += [r["note"], ""]
            for f in r["failing"][:MAX_LISTED]:
                out.append(f"- FAIL {f}")
            if len(r["failing"]) > MAX_LISTED:
                out.append(f"- ... and {len(r['failing']) - MAX_LISTED} more")
    out += ["", f"**RESULT: {'PASS' if ok else 'FAIL'}**", ""]
    (common.PARITY / "STATUS.md").write_text("\n".join(out))
    print("\n".join(out[4:4 + len(layers) + 2]) + f"\nRESULT: {'PASS' if ok else 'FAIL'}  (parity/STATUS.md)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Mechanical goal check: `make verify-goal` (stdlib only; run with parity/.venv/bin/python).

Prints a checklist, writes docs/GOAL_STATUS.md (PASS/FAIL + evidence per check) and exits non-zero if any check fails.
Checks are independent: one failing never hides another. Heavy checks never rerun the benchmark; they read artefacts
(docs/results/results.json, parity/STATUS.md, GitHub run results). See docs/goal.md.

  verify_goal.py [--scope port|bench|all] [--fast] [--budget USD] [--only P1,B3] [--no-write] [--gen-inventory]

--scope port (default): P1-P6 and R1-R3 decide the exit code; B1-B4 are listed as SKIPPED (benchmark goal), not run.
--scope bench: B1-B4 and R1-R3; P1-P6 are listed as SKIPPED (port goal).  --scope all: everything.

--fast (make verify-goal FAST=1) skips the slow local `make parity` rerun.
--gen-inventory adds any new oracle symbol to parity/inventory.toml as `pending` (never edits existing entries).
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GH_REPO = "SARTHAK2511/GoHand"
EMAIL = "90795608+SARTHAK2511@users.noreply.github.com"
ALLOWED_BOT_EMAILS: set[str] = set()  # Dependabot only if its PR commits are merged; none today

# ---- configuration -------------------------------------------------------------------------------------------------
ORACLE_DIR = Path(os.environ.get("FREEHAND_UPSTREAM", ROOT.parent / "freehand")) / "src/freehand/runtime"
INVENTORY = ROOT / "parity/inventory.toml"
REQUIRED_SESSION_PREFIXES = ["observer_", "hooks_", "inbox_", "switch_api_", "tools_gate_", "ws_steer_", "copilot_"]
MIN_SESSIONS_PER_PREFIX = 3
MAX_RUNTIME_SKIPS = 0            # raise only together with justified entries in SKIPS_FILE
SKIPS_FILE = ROOT / "parity/runtime_tests/skips.toml"   # max = N ; [skips] "<test id>" = "<one-line justification>"
DOCS_ONLY = re.compile(r"^docs/|\.md$")  # paths a commit may touch after a run/report and still count as "HEAD"
MAX_SKIPPED_TASK_FRACTION = 0.35
WORDING_SCAN = ["README.md", "CHANGELOG.md", ".github/workflows/release.yml"]  # plus every tracked docs/ file
WORDING_SKIP = {"docs/GOAL_STATUS.md", "docs/goal.md"}  # they describe these checks
WORDING_BAD = [r"out of scope", r"not a complete", r"honest", r"portkey"]
WORDING_ALLOW: dict[str, set[str]] = {}  # path -> bad patterns exempt in that file (functional fixtures only)
FORBIDDEN_IN_TREE = [r"procure" + r"yard\.com", r"/Users/" + r"sarthak", r"Sarthak" + r"-pyard"]
HYGIENE_FILE = re.compile(r"\.(pyc|log|bak|orig|zip|tar|tgz|gz|bz2|xz|7z|rar|bundle)$", re.I)
HYGIENE_DIR = {"backup", "backups", "archive", "archives", "bundle", "bundles"}
HYGIENE_ALLOW_PREFIX = ("bench/sanity_tasks/",)  # task fixtures whose content is the test input (e.g. a sample access.log)
IGNORE_SAMPLES = ["bin/x", "dist/x", "bench/jobs/x/y", "bench/jobs_x/y", "bench/logs/x.log", "parity/logs/x.log"]
INTERACTIVE = re.compile(r"observer|hook|inbox|switch_api|tools_gate|steer|websocket|^ws|copilot", re.I)


SCOPES = {"port": "PR", "bench": "BR", "all": "PBR"}   # check-ID prefixes that run and count, per scope
SKIP_LABEL = {"P": "SKIPPED (port goal)", "B": "SKIPPED (benchmark goal)"}


def in_scope(cid: str, scope: str) -> bool:
    return cid[0] in SCOPES[scope]


def sh(cmd, cwd=ROOT, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def git(*a):
    rc, out, err = sh(["git", *a])
    if rc:
        raise RuntimeError(f"git {' '.join(a)}: {err.strip()}")
    return out


def head_sha():
    return git("rev-parse", "HEAD").strip()


def docs_only_between(old: str, new: str) -> bool:
    if old == new:
        return True
    if sh(["git", "merge-base", "--is-ancestor", old, new])[0]:
        return False
    names = git("diff", "--name-only", old, new).split()
    return all(DOCS_ONLY.search(n) for n in names)


# ---- P1/P2: inventory ----------------------------------------------------------------------------------------------
def py_symbols(oracle_dir: Path) -> list[str]:
    """`file.py::Class.method` / `file.py::func` for every top-level function, class and (nested) method."""
    out = []

    def walk(body, prefix, fname):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(f"{fname}::{prefix}{n.name}")
            elif isinstance(n, ast.ClassDef):
                out.append(f"{fname}::{prefix}{n.name}")
                walk(n.body, f"{prefix}{n.name}.", fname)

    for f in sorted(oracle_dir.glob("*.py")):
        walk(ast.parse(f.read_text()).body, "", f.name)
    return out


def load_inventory(p: Path) -> dict:
    return tomllib.loads(p.read_text()) if p.exists() else {}


def check_inventory(py: list[str], inv: dict, go: set[str]):
    unmapped = [s for s in py if s not in inv]
    stale = [k for k in inv if k not in set(py)]
    pend = [k for k, v in inv.items() if "pending" in v]
    unp = [k for k, v in inv.items() if "unported" in v]
    bad = [k for k, v in inv.items() if not any(x in v for x in ("go", "pending", "unported"))]
    missing = [(k, v["go"]) for k, v in inv.items() if "go" in v and v["go"] not in go]
    problems = []
    for label, xs in (("unmapped", unmapped), ("stale entries", stale), ("pending", pend), ("unported", unp),
                      ("malformed", bad), ("Go target missing", [f"{k}->{g}" for k, g in missing])):
        if xs:
            problems.append((label, xs))
    ok = not problems
    ev = [f"{len(py)} oracle symbols, {len(inv)} inventory entries, {sum('go' in v for v in inv.values())} mapped to existing Go symbols"]
    for label, xs in problems:
        ev.append(f"{len(xs)} {label}: " + ", ".join(xs[:8]) + (" ..." if len(xs) > 8 else ""))
    return ok, ev


def check_wiring(inv: dict, reach: set[str], loop_refs: set[str]):
    bad, n = [], 0
    for k, v in inv.items():
        g = v.get("go")
        if not g:
            continue
        n += 1
        mode = v.get("wire", "main")
        if v.get("dead_in_oracle"):
            continue  # nothing in the pinned runtime calls it (only tests or nobody), so no path reaches it
        if g not in reach:
            bad.append(f"{k}->{g} (not reachable from cmd/gohand)")
        elif mode == "loop" and g not in loop_refs:
            bad.append(f"{k}->{g} (not referenced from internal/loop)")
    ev = [f"{n} mapped symbols checked ({sum(v.get('wire') == 'loop' for v in inv.values())} must also be referenced from internal/loop; "
          f"{sum('dead_in_oracle' in v for v in inv.values())} have no caller in the oracle)"]
    if bad:
        ev.append(f"{len(bad)} not wired: " + "; ".join(bad[:6]) + (" ..." if len(bad) > 6 else ""))
    return not bad, ev


def gen_inventory(py: list[str], inv: dict, go: set[str]) -> str:
    """Append `pending`/guessed entries for symbols missing from inv; returns new TOML text."""
    def norm(s):
        return s.replace("_", "").lower()

    pref = {"agent.py": ["internal/loop"], "auth.py": ["internal/auth"], "calltrace.py": ["internal/calltrace"],
            "compaction.py": ["internal/compaction"], "progress.py": ["internal/progress"],
            "shellenv.py": ["internal/shellenv", "internal/bashtool"], "wsclient.py": ["internal/wsclient"],
            "providers.py": ["internal/providers/responses", "internal/providers/chat", "internal/providers/anthropic",
                             "internal/providers/common"],
            "copilot.py": ["internal/providers/copilot", "internal/copilot"]}
    plain, meth = {}, {}
    for g in go:
        d, _, rest = g.partition(".")
        parts = rest.split(".")
        if len(parts) == 1:
            plain.setdefault(norm(parts[0]), []).append(g)
        else:
            meth.setdefault((norm(parts[0]), norm(parts[1])), []).append(g)

    def pick(cands, dirs):
        for d in dirs:
            c = [x for x in cands if x.startswith(d + ".")]
            if len(c) == 1:
                return c[0]
        return cands[0] if len(cands) == 1 and not dirs else None

    lines = []
    for s in py:
        if s in inv:
            continue
        fname, _, name = s.partition("::")
        dirs = pref.get(fname, [])
        *cls, last = name.split(".")
        guess = None
        if cls:
            c = cls[-1]
            if last == "__init__":
                guess = pick(plain.get(norm("new" + c), []), dirs)
            if last.startswith("__") and last.endswith("__"):  # dunders are subsumed by the ported type
                guess = guess or pick(plain.get(norm(c), []), dirs)
            guess = guess or pick(meth.get((norm(c), norm(last)), []), dirs) \
                or pick(plain.get(norm(c + last), []), dirs) or pick(plain.get(norm(last), []), dirs)
        else:
            guess = pick(plain.get(norm(last), []), dirs)
        if guess:
            wire = '\nwire = "loop"' if INTERACTIVE.search(name) or INTERACTIVE.search(fname) else ""
            lines.append(f'["{s}"]\ngo = "{guess}"{wire}\n')
        else:
            lines.append(f'["{s}"]\npending = "no Go symbol found by name: map it to the Go counterpart or port it"\n')
    return ("\n".join(lines)) if lines else ""


# ---- P3/P4/P5: parity ----------------------------------------------------------------------------------------------
def parse_status(text: str) -> dict:
    out = {}
    for key, label in (("go", "go test"), ("diff", "differential sessions"), ("rt", "Freehand runtime tests on Go")):
        m = re.search(r"\|\s*" + re.escape(label) + r"[^|]*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|", text)
        if m:
            out[key] = tuple(int(x) for x in m.groups())  # pass, fail, skip
    m = re.search(r"\*\*RESULT:\s*(PASS|FAIL)\*\*", text)
    out["result"] = m.group(1) if m else None
    return out


def check_sessions(names: list[str], st: dict, prefixes: list[str], minimum: int, failing_text: str = ""):
    problems = []
    counts = {}
    for p in prefixes:
        mine = [n for n in names if n.startswith(p)]
        counts[p] = len(mine)
        if len(mine) < minimum:
            problems.append(f"{p}* has {len(mine)} sessions (< {minimum})")
        broken = [n for n in mine if re.search(r"(^|\s)" + re.escape(n) + r"\s*->", failing_text)]
        if broken:
            problems.append(f"{p}* failing: {', '.join(broken)}")
    d = st.get("diff")
    if d is None:
        problems.append("no differential row in parity/STATUS.md")
    else:
        if d[1]:
            problems.append(f"{d[1]} differential sessions fail in STATUS.md")
        if d[0] < len(names):
            problems.append(f"STATUS.md passes {d[0]} sessions but {len(names)} exist (stale STATUS.md; rerun make parity)")
    ev = ["sessions per prefix: " + ", ".join(f"{p}{c}" for p, c in counts.items()) + f"; {len(names)} total"]
    return not problems, ev + problems


def check_skips(st: dict, skips: dict | None, maxn: int, junit_names: list[str] | None = None):
    rt = st.get("rt")
    if rt is None:
        return False, ["no runtime-tests row in parity/STATUS.md"]
    n = rt[2]
    if n == 0:
        return rt[1] == 0, [f"runtime tests on Go: {rt[0]} pass, {rt[1]} fail, 0 skipped"]
    ev = [f"{n} runtime tests skipped (allowed {maxn})"]
    if skips is None:
        return False, ev + [f"no allowlist {SKIPS_FILE.relative_to(ROOT)} with justifications"]
    just = skips.get("skips", {})
    limit = min(maxn, skips.get("max", 0))
    ok = n <= limit and len(just) >= n and all(str(v).strip() for v in just.values())
    if junit_names is not None:
        unlisted = [t for t in junit_names if t not in just]
        if unlisted:
            ok = False
            ev.append(f"{len(unlisted)} skipped tests lack a justification: " + ", ".join(unlisted[:5]))
    if n > limit:
        ev.append(f"skip count {n} exceeds configured max {limit}")
    if len(just) < n:
        ev.append(f"only {len(just)} justifications for {n} skips")
    return ok and rt[1] == 0, ev


def junit_skipped(p: Path) -> list[str] | None:
    if not p.exists():
        return None
    import xml.etree.ElementTree as ET
    out = []
    for tc in ET.parse(p).getroot().iter("testcase"):
        if tc.find("skipped") is not None:
            out.append(f"{tc.get('classname')}::{tc.get('name')}")
    return out


def check_gh_runs(runs: dict[str, list[dict]], head: str, ancestor_ok, workflows_ubuntu: dict[str, bool]):
    """runs: workflow file -> gh run list rows. A run counts for HEAD if its sha is HEAD or HEAD only differs in docs."""
    problems, ev = [], []
    for wf, rows in runs.items():
        rows = sorted(rows, key=lambda r: r.get("createdAt", ""), reverse=True)
        mine = [r for r in rows if ancestor_ok(r["headSha"], head)]
        if not mine:
            problems.append(f"{wf}: no run on HEAD {head[:8]} (push, then dispatch it)")
            continue
        r = mine[0]
        if r.get("status") != "completed" or r.get("conclusion") != "success":
            problems.append(f"{wf}: latest run on HEAD is {r.get('status')}/{r.get('conclusion')} {r.get('url', '')}")
        else:
            ev.append(f"{wf}: success on {r['headSha'][:8]}" + ("" if r["headSha"] == head else " (HEAD differs only in docs)"))
        if not workflows_ubuntu.get(wf):
            problems.append(f"{wf}: does not run on ubuntu")
    return not problems, ev + problems


def workflow_is_ubuntu(path: Path) -> bool:
    return path.exists() and "ubuntu" in path.read_text()


# ---- P6: docs ------------------------------------------------------------------------------------------------------
BENCH_BOX = re.compile(r"full terminal-bench 2\.0 results", re.I)   # the one unticked bullet the port goal allows


def check_readme(readme: str, status_md: str):
    problems = []
    m = re.search(r"^## Status\b.*?(?=^## |\Z)", readme, re.S | re.M)
    if not m:
        problems.append("README has no Status section")
    else:
        sec = m.group(0)
        open_ = [l for l in re.findall(r"- \[ \][^\n]*", sec) if not BENCH_BOX.search(l)]
        if open_:
            problems.append(f"{len(open_)} unchecked port box(es) in README Status: " + "; ".join(x[6:60] for x in open_[:4]))
    for label, text in (("README", readme), ("docs/status.md", status_md)):
        for pat in (r"in progress", r"still being ported", r"\bpending\b", r"still in progress"):
            if re.search(pat, text, re.I):
                problems.append(f"{label} still says '{pat}'")
    if [l for l in re.findall(r"- \[ \][^\n]*", readme) if not BENCH_BOX.search(l)]:
        problems.append("README has unchecked boxes")
    return not problems, problems or ["README Status: every port item ticked (only the benchmark-results bullet may be open); no 'in progress'/'pending' wording left"]


# ---- B*: benchmark -------------------------------------------------------------------------------------------------
def check_coverage(man: dict | None, dataset: list[str], maxfrac: float):
    if man is None:
        return False, ["docs/results/results.json missing (run `make report`)"]
    rows = {r["task"]: r for r in man.get("tasks", [])}
    problems = []
    gone = [t for t in dataset if t not in rows]
    if gone:
        problems.append(f"{len(gone)} dataset tasks absent from manifest: " + ", ".join(gone[:6]))
    skipped, both, partial, incomplete = [], 0, [], []
    for t in dataset:
        r = rows.get(t)
        if not r:
            continue
        if r.get("skipped"):
            if len(str(r["skipped"]).strip()) < 10:
                problems.append(f"{t}: skip reason too short")
            skipped.append(t)
            continue
        hs = r.get("harnesses", {})
        if set(hs) != {"freehand", "gohand"}:
            partial.append(f"{t}({','.join(sorted(hs)) or 'none'})")
            continue
        for h, x in hs.items():
            tok = x.get("tokens") or {}
            if any(v is None for v in (x.get("reward"), x.get("class"), x.get("real_cost_usd"), x.get("wall_seconds"),
                                       tok.get("input"), tok.get("output"))):
                incomplete.append(f"{t}/{h}")
        both += 1
    if partial:
        problems.append(f"{len(partial)} tasks not run on both harnesses: " + ", ".join(partial[:6]) + (" ..." if len(partial) > 6 else ""))
    if incomplete:
        problems.append(f"{len(incomplete)} trials missing fields: " + ", ".join(incomplete[:6]))
    if dataset and len(skipped) > maxfrac * len(dataset):
        problems.append(f"{len(skipped)} of {len(dataset)} tasks skipped (> {int(maxfrac * 100)}%)")
    ev = [f"{len(dataset)} dataset tasks: {both} run on both harnesses, {len(skipped)} skipped with reason"]
    return not problems, ev + problems


def check_failures(man: dict | None, report: str):
    if man is None:
        return False, ["docs/results/results.json missing"]
    bad = {"freehand": [], "gohand": []}
    for r in man.get("tasks", []):
        for h, x in r.get("harnesses", {}).items():
            if x.get("class") == "harness-caused":
                bad[h].append(r["task"])
    ev = [f"GoHand harness-caused failures: {len(bad['gohand'])}; Freehand harness-caused failures: {len(bad['freehand'])}"]
    problems = []
    if bad["gohand"]:
        problems.append("GoHand harness-caused: " + ", ".join(bad["gohand"][:8]))
    if not re.search(r"Freehand harness-caused failures:\s*\*\*\d+\*\*", report):
        problems.append("REPORT.md does not state the Freehand harness-caused count")
    if not any(h for r in man.get("tasks", []) for h in r.get("harnesses", {})):
        problems.append("no trials recorded")
    return not problems, ev + problems


def check_spend(man: dict | None, report: str, budget: float):
    if man is None:
        return False, ["docs/results/results.json missing"]
    tot = sum((x.get("real_cost_usd") or 0) for r in man.get("tasks", []) if not r.get("skipped")
              for x in r.get("harnesses", {}).values())
    flat = sum((x.get("metered_cost_usd") or 0) for r in man.get("tasks", []) if not r.get("skipped")
               for x in r.get("harnesses", {}).values())
    ev = [f"real GLM-5 cost ${tot:.2f} of budget ${budget:.2f} (flat status-line meter ${flat:.2f}, not used)"]
    problems = []
    if tot > budget:
        problems.append(f"real cost ${tot:.2f} exceeds budget ${budget:.2f}")
    m = re.search(r"Real GLM-5 spend[^*]*\*\*\$([\d.]+)\*\* of budget \*\*\$([\d.]+)\*\*", report)
    if not m:
        problems.append("REPORT.md does not state real spend and budget")
    elif abs(float(m.group(1)) - tot) > 0.011:
        problems.append(f"REPORT.md states ${m.group(1)} but manifest sums to ${tot:.2f}")
    return not problems, ev + problems


def check_freshness(man: dict | None, report: str, head: str, newest_trial_epoch: float | None, ancestor_ok):
    if man is None:
        return False, ["docs/results/results.json missing"]
    problems, ev = [], []
    if newest_trial_epoch is None:
        problems.append("no trial result.json under bench/jobs/{freehand,gohand}-tb2 to compare against")
    elif man.get("generated_epoch", 0) <= newest_trial_epoch:
        problems.append("report is older than the newest trial result (rerun `make report`)")
    else:
        ev.append("report generated after the newest trial")
    sha = man.get("git_sha", "")
    if not sha or sha == "unknown" or not ancestor_ok(sha, head):
        problems.append(f"report sha {sha[:8] or '?'} is not HEAD {head[:8]} (or HEAD differs outside docs)")
    else:
        ev.append(f"report sha {sha[:8]} matches HEAD{'' if sha == head else ' (docs-only difference)'}")
    if sha and sha not in report:
        problems.append("REPORT.md header does not record the manifest sha")
    return not problems, ev + problems


# ---- R*: repository ------------------------------------------------------------------------------------------------
def check_hygiene(dirty: list[str], tracked: list[str], ignored_ok: dict[str, bool]):
    problems = []
    if dirty:
        problems.append(f"working tree not clean: {', '.join(dirty[:6])}")
    tracked = [t for t in tracked if not t.startswith(HYGIENE_ALLOW_PREFIX)]
    bad = [t for t in tracked if HYGIENE_FILE.search(t) or HYGIENE_DIR & {c.lower() for c in t.split("/")[:-1]}]
    if bad:
        problems.append(f"{len(bad)} junk files tracked: {', '.join(bad[:6])}")
    miss = [p for p, ok in ignored_ok.items() if not ok]
    if miss:
        problems.append(f".gitignore does not cover: {', '.join(miss)}")
    return not problems, problems or [f"clean tree; {len(tracked)} tracked files, none junk; ignore rules cover {len(ignored_ok)} sample paths"]


def check_identity(commits: list[tuple[str, str, str]], tags: list[tuple[str, str, str, str]], cfg_email: str,
                   secrets_rc: int, tree_hits: list[str]):
    problems = []
    ok_emails = {EMAIL} | ALLOWED_BOT_EMAILS
    bad = [c[0][:8] for c in commits if c[1] not in ok_emails or c[2] not in ok_emails]
    if bad:
        problems.append(f"{len(bad)} commits with wrong author/committer email: {', '.join(bad[:6])}")
    badt = [t[0] for t in tags if t[2] not in ok_emails or t[3] not in ok_emails or (t[1] and t[1] not in ok_emails)]
    if badt:
        problems.append(f"tags with wrong identity: {', '.join(badt)}")
    if cfg_email != EMAIL:
        problems.append(f"git config user.email is {cfg_email!r}")
    if secrets_rc:
        problems.append("scripts/check-secrets.sh failed")
    if tree_hits:
        problems.append(f"{len(tree_hits)} forbidden strings in tree: {', '.join(tree_hits[:5])}")
    return not problems, problems or [f"{len(commits)} commits and {len(tags)} tags all {EMAIL}; secrets scan ok; no forbidden strings"]


def check_wording(files: dict[str, str]):
    hits = []
    for path, text in sorted(files.items()):
        if path in WORDING_SKIP:
            continue
        for pat in WORDING_BAD:
            if pat in WORDING_ALLOW.get(path, set()):
                continue
            n = len(re.findall(pat, text, re.I))
            if n:
                hits.append(f"{path} ({pat!r} x{n})")
    return not hits, hits or [f"{len(files)} files scanned, none contain {', '.join(repr(p) for p in WORDING_BAD)}"]


# ---- collection (I/O) ----------------------------------------------------------------------------------------------
def run_gosyms():
    rc, out, err = sh(["go", "run", "./scripts/gosyms"], timeout=300)
    if rc:
        raise RuntimeError(f"go run ./scripts/gosyms failed: {err.strip()[:300]}")
    d = json.loads(out)
    return set(d["symbols"]), set(d["reachable"]), set(d["loop_refs"])


def session_names() -> list[str]:
    py = ROOT / "parity/.venv/bin/python"
    code = "import json,run_diff;print(json.dumps(sorted(run_diff.discover())))"
    rc, out, err = sh([str(py if py.exists() else sys.executable), "-c", code], cwd=ROOT / "parity/diff")
    if rc:
        raise RuntimeError(f"session discovery failed: {err.strip()[-300:]}")
    return json.loads(out)


def read(p: Path) -> str:
    return p.read_text(errors="replace") if p.exists() else ""


def load_manifest() -> dict | None:
    p = ROOT / "docs/results/results.json"
    return json.loads(p.read_text()) if p.exists() else None


def gh_runs() -> dict[str, list[dict]]:
    out = {}
    for wf in ("parity.yml", "ci.yml"):
        rc, o, e = sh(["gh", "run", "list", "-R", GH_REPO, "--workflow", wf, "--limit", "40", "--json",
                       "headSha,status,conclusion,createdAt,url"], timeout=120)
        if rc:
            raise RuntimeError(f"gh run list {wf}: {e.strip()[:200]}")
        out[wf] = json.loads(o)
    return out


def git_dirty() -> list[str]:
    lines = [l[3:] for l in git("status", "--porcelain").splitlines()]
    return [l for l in lines if l != "docs/GOAL_STATUS.md"]


def main_checks(a) -> list[tuple[str, str, bool, list[str]]]:
    results = []
    head = head_sha()
    ctx: dict = {}

    def lazy(key, fn):
        if key not in ctx:
            ctx[key] = fn()
        return ctx[key]

    def run(cid, title, fn):
        if a.only and cid not in a.only:
            return
        if not in_scope(cid, a.scope):
            results.append((cid, title, None, [SKIP_LABEL[cid[0]]]))
            return
        try:
            ok, ev = fn()
        except Exception as e:  # a crashing check is a failing check, never a skipped one
            ok, ev = False, [f"check crashed: {type(e).__name__}: {e}"]
        results.append((cid, title, bool(ok), ev))

    st_path = ROOT / "parity/STATUS.md"
    if not a.fast and in_scope("P", a.scope) and (not a.only or {"P3", "P4", "P5"} & set(a.only)):
        sh(["make", "parity"], timeout=3600)
    status = lambda: parse_status(read(st_path))
    anc = docs_only_between

    run("P1", "oracle inventory fully mapped to Go", lambda: check_inventory(
        py_symbols(ORACLE_DIR), load_inventory(INVENTORY), lazy("go", run_gosyms)[0]))
    run("P2", "mapped symbols wired into cmd/gohand", lambda: check_wiring(
        load_inventory(INVENTORY), lazy("go", run_gosyms)[1], lazy("go", run_gosyms)[2]))
    run("P3", "differential sessions for interactive features", lambda: check_sessions(
        session_names(), status(), REQUIRED_SESSION_PREFIXES, MIN_SESSIONS_PER_PREFIX, read(st_path)))
    run("P4", "runtime tests: skips justified or zero", lambda: check_skips(
        status(), tomllib.loads(read(SKIPS_FILE)) if SKIPS_FILE.exists() else None, MAX_RUNTIME_SKIPS,
        junit_skipped(ROOT / "parity/logs/runtime_tests.xml")))

    def p5():
        st = status()
        problems = []
        if a.fast:
            note = "FAST: local make parity rerun skipped"
        else:
            note = "local make parity rerun"
            if st.get("result") != "PASS":
                problems.append(f"local parity/STATUS.md RESULT is {st.get('result')}")
        ok, ev = check_gh_runs(gh_runs(), head, anc, {w: workflow_is_ubuntu(ROOT / ".github/workflows" / w)
                                                      for w in ("parity.yml", "ci.yml")})
        return ok and not problems, [note] + problems + ev
    run("P5", "parity green locally and on GitHub (ubuntu)", p5)
    run("P6", "README/status docs say done", lambda: check_readme(read(ROOT / "README.md"), read(ROOT / "docs/status.md")))

    man = lambda: lazy("man", load_manifest)
    rep = lambda: read(ROOT / "docs/results/REPORT.md")
    dataset = lambda: sorted(p.name for p in (ROOT / "bench/datasets/terminal-bench-2/terminal-bench-2").iterdir()
                             if (p / "task.toml").exists())
    run("B1", "every TB2 task on both harnesses or skipped with reason",
        lambda: check_coverage(man(), dataset(), MAX_SKIPPED_TASK_FRACTION))
    run("B2", "no GoHand harness-caused failures", lambda: check_failures(man(), rep()))
    run("B3", "real spend within budget", lambda: check_spend(man(), rep(), a.budget))

    def newest():
        ts = [p.stat().st_mtime for h in ("freehand", "gohand") for p in (ROOT / "bench/jobs" / f"{h}-tb2").glob("*/*/result.json")]
        return max(ts) if ts else None
    run("B4", "report newer than trials and from HEAD", lambda: check_freshness(man(), rep(), head, newest(), anc))

    run("R1", "repo hygiene", lambda: check_hygiene(
        git_dirty(), git("ls-files").split("\n")[:-1] if git("ls-files") else [],
        {p: sh(["git", "check-ignore", "-q", "--no-index", p])[0] == 0 for p in IGNORE_SAMPLES}))

    def r2():
        commits = [tuple(l.split("\t")) for l in git("log", "--format=%H\t%ae\t%ce", "HEAD").splitlines()]
        tags = []
        for t in git("tag", "-l").split():
            c = git("log", "-1", "--format=%ae\t%ce", t + "^{commit}").strip().split("\t")
            tagger = git("for-each-ref", "--format=%(taggeremail)", f"refs/tags/{t}").strip().strip("<>")
            tags.append((t, tagger, c[0], c[1]))
        cfg = sh(["git", "config", "user.email"])[1].strip()
        rc = sh(["bash", "scripts/check-secrets.sh"])[0]
        pat = "|".join(FORBIDDEN_IN_TREE)
        _, hits, _ = sh(["git", "grep", "-I", "-l", "-E", pat, "--", ".", ":!scripts/check-secrets.sh"])
        return check_identity(commits, tags, cfg, rc, hits.split())
    run("R2", "identity and secrets", r2)

    def r3():
        names = [n for n in git("ls-files").split() if n in WORDING_SCAN or n.startswith("docs/")]
        return check_wording({n: read(ROOT / n) for n in names})
    run("R3", "wording", r3)
    return results


def render(results, a, head) -> str:
    skipped = [r for r in results if r[2] is None]
    results = [r for r in results if r[2] is not None]
    npass = sum(r[2] for r in results)
    L = ["# Goal status", "",
         "Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).", "",
         f"- commit: `{head}`", f"- mode: {'FAST (no local make parity rerun)' if a.fast else 'full'}",
         f"- scope: {a.scope}", f"- budget: ${a.budget:.2f}", f"- **{npass}/{len(results)} checks pass**"
         + ("" if npass == len(results) else " (goal NOT met)"), "", "| ID | Result | Check |", "|---|---|---|"]
    L += [f"| {i} | {'PASS' if ok else 'FAIL'} | {t} |" for i, t, ok, _ in results]
    L += [f"| {i} | {ev[0]} | {t} |" for i, t, _, ev in skipped]
    L += ["", "## Evidence", ""]
    for i, t, ok, ev in results:
        L.append(f"### {i} {'PASS' if ok else 'FAIL'}: {t}")
        L += [f"- {e}" for e in ev] + [""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", choices=sorted(SCOPES), default="port")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--budget", type=float, default=float(os.environ.get("BUDGET") or 100))
    ap.add_argument("--only", default="")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--gen-inventory", action="store_true")
    a = ap.parse_args(argv)
    a.only = {x for x in a.only.split(",") if x}
    if a.gen_inventory:
        go = run_gosyms()[0]
        inv = load_inventory(INVENTORY)
        add = gen_inventory(py_symbols(ORACLE_DIR), inv, go)
        head = "# Oracle runtime symbol -> Go symbol. See docs/goal.md. Keys are `file.py::Class.method`.\n" \
               "# Each entry: go = \"internal/pkg.Type.Method\" [wire = \"loop\" | dead_in_oracle = \"reason\"], or pending/unported = \"reason\" (both fail P1).\n\n"
        text = read(INVENTORY) if INVENTORY.exists() else head
        INVENTORY.write_text(text + ("\n" if text and not text.endswith("\n\n") else "") + add)
        print(f"added {add.count('[\"')} entries to {INVENTORY.relative_to(ROOT)}")
        return 0
    results = main_checks(a)
    head = head_sha()
    for i, t, ok, ev in results:
        if ok is None:
            print(f"[SKIP] {i} {t}: {ev[0]}")
            continue
        print(f"[{'PASS' if ok else 'FAIL'}] {i} {t}")
        print(f"       {ev[0][:200]}" if ev else "")
        for e in ev[1:3] if not ok else []:
            print(f"       {e[:200]}")
    counted = [r for r in results if r[2] is not None]
    npass = sum(r[2] for r in counted)
    print(f"\n[{a.scope}] {npass}/{len(counted)} checks pass, {len(results) - len(counted)} skipped"
          + ("" if npass == len(counted) else " -- goal NOT met"))
    if not a.no_write and not a.only:
        (ROOT / "docs/GOAL_STATUS.md").write_text(render(results, a, head))
        print("wrote docs/GOAL_STATUS.md")
    return 0 if npass == len(counted) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Memory footprint and startup time: Python Freehand vs gohand (Go), on the same scripted fake-server sessions.

    parity/.venv/bin/python bench/memory/measure.py [--runs 7] [--start-runs 15] [--scenario NAME]... [--skip-startup]

Stdlib only. No real model calls: every session talks to Freehand's local fake Responses server (parity/diff).
Per run: fresh session dir + fresh server; the agent process is the Popen child (run.sh / the Go wrapper `exec`s into
it). Peak RSS is taken three ways: agent process sampled with `ps` (~20 ms), whole descendant tree sampled the same
way (sum of RSS), and ru_maxrss from os.wait4() for the child. Results go to bench/memory/results.json and markdown
tables are printed to stdout.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "parity" / "diff"))
import diffkit  # noqa: E402
from diffkit import Session, fakes  # noqa: E402

MB = 1024 * 1024
SAMPLE_S = 0.02


# ---- scenarios -------------------------------------------------------------------------------------------------- #
def hello_idle():
    return fakes.FakeResponses([[fakes.say("done")]])


def bash30():
    s = [[fakes.call("bash", i, command=f"echo step {i}; ls -la | head -5")] for i in range(30)]
    return fakes.FakeResponses(s + [[fakes.say("finished")]])


def out4mb():
    cmd = "yes 'line of tool output 0123456789 abcdefghij' | head -c 4194304"
    return fakes.FakeResponses([[fakes.call("bash", 1, command=cmd)], [fakes.say("finished")]])


def long_compaction():
    # 200 bash turns of ~2 KB output; compaction threshold low enough to trigger. Every entry is a callable so the
    # summary request (no "tools" in the body) gets a summary regardless of where it lands in the sequence.
    def entry(i):
        def f(body):
            if not body.get("tools"):
                return [fakes.say("## Goal\ncheckpoint summary")]
            return [fakes.call("bash", i, command="head -c 2000 /dev/zero | tr '\\0' 'y'")]
        return f
    return fakes.FakeResponses([entry(i) for i in range(200)] + [[fakes.say("finished")]])


def stream5mb():
    return fakes.FakeResponses([[fakes.say("z" * (5 * MB))]])


SCENARIOS = {
    "hello_idle": Session(name="hello_idle", make_server=hello_idle, url_suffix="/v1", expect_rc=0,
                          doc="1 turn, no tools"),
    "bash30": Session(name="bash30", make_server=bash30, url_suffix="/v1", expect_rc=0,
                      doc="30 turns, one bash call each, then finish"),
    "out4mb": Session(name="out4mb", make_server=out4mb, url_suffix="/v1", expect_rc=0,
                      doc="one bash call printing 4 MiB (truncation path)"),
    "compaction200": Session(name="compaction200", make_server=long_compaction, url_suffix="/v1", expect_rc=0,
                             config={"compaction": {"enabled": True, "threshold_tokens": 1100,
                                                    "keep_recent_tokens": 2000}},
                             doc="200 bash turns x ~2 KB output, compaction threshold 1100 tokens (the fake server reports input_tokens = 1000 + request index)"),
    "stream5mb": Session(name="stream5mb", make_server=stream5mb, url_suffix="/v1", expect_rc=0,
                         doc="one streamed response whose single text delta is 5 MiB"),
}


# ---- measuring one run ------------------------------------------------------------------------------------------- #
def ps_table() -> dict[int, tuple[int, int]]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout
    t = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) == 3:
            t[int(p[0])] = (int(p[1]), int(p[2]))          # pid -> (ppid, rss KiB)
    return t


def tree(t: dict, root: int) -> list[int]:
    kids: dict[int, list[int]] = {}
    for pid, (pp, _) in t.items():
        kids.setdefault(pp, []).append(pid)
    out, stack = [], [root]
    while stack:
        p = stack.pop()
        if p in t:
            out.append(p)
        stack.extend(kids.get(p, []))
    return out


def start(s: Session, root: Path, impl: str, go_bin: str):
    """Set up a fresh session like diffkit.run_side and Popen the agent. Returns (proc, srv, h)."""
    root.mkdir(parents=True, exist_ok=True)
    srv = s.make_server()
    h = fakes.make_session(root, srv.url + s.url_suffix, **s.config)
    if s.task is not None:
        (h / "task.md").write_text(s.task)
    env = diffkit._env(h, root / "freehand-home", s.env)
    if impl == "python":
        cmd = ["bash", str(h / "src" / "run.sh")]
    else:
        cmd = ["bash", "-c", 'cd "$FREEHAND_SESSION" || exit 2; mkdir -p log .state; exec "$GOHAND_BIN" 2>> log/stderr.log']
        env["GOHAND_BIN"] = go_bin
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return p, srv, h


def run_mem(s: Session, impl: str, go_bin: str, timeout=240) -> dict:
    with tempfile.TemporaryDirectory(prefix="bhmem") as d:
        p, srv, h = start(s, Path(d) / "r", impl, go_bin)
        agent_peak = tree_peak = 0
        nsamp = 0
        t0 = time.time()
        rusage = None
        try:
            while True:
                t = ps_table()
                if p.pid in t:
                    agent_peak = max(agent_peak, t[p.pid][1])
                    tree_peak = max(tree_peak, sum(t[x][1] for x in tree(t, p.pid)))
                    nsamp += 1
                pid, status, ru = os.wait4(p.pid, os.WNOHANG)
                if pid:
                    rusage = ru
                    rc = os.waitstatus_to_exitcode(status)
                    break
                if time.time() - t0 > timeout:
                    p.kill()
                    os.wait4(p.pid, 0)
                    raise TimeoutError(s.name)
                time.sleep(SAMPLE_S)
            wall = time.time() - t0
            compacted = len(list(h.glob("**/compaction-*.json")))
            reqs = len(srv.requests)
        finally:
            srv.close()
    mac = sys.platform == "darwin"
    return {"rc": rc, "wall_s": wall, "samples": nsamp, "requests": reqs, "compaction_files": compacted,
            "agent_ps_mib": agent_peak / 1024, "tree_ps_mib": tree_peak / 1024,
            "wait4_maxrss_mib": rusage.ru_maxrss / (MB if mac else 1024)}


def run_start(impl: str, go_bin: str) -> float:
    """Seconds from Popen to the fake server receiving the first model request."""
    s = SCENARIOS["hello_idle"]
    with tempfile.TemporaryDirectory(prefix="bhmem") as d:
        t0 = time.perf_counter()
        p, srv, _ = start(s, Path(d) / "r", impl, go_bin)
        try:
            while not srv.requests:
                time.sleep(0.0005)
                if time.perf_counter() - t0 > 60:
                    raise TimeoutError("no request")
            dt = time.perf_counter() - t0
        finally:
            p.kill()
            os.wait4(p.pid, 0)
            srv.close()
    return dt


def stats(xs):
    return {"min": min(xs), "median": statistics.median(xs), "max": max(xs), "n": len(xs)}


def du_kib(path: Path) -> int:
    return int(subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True).stdout.split()[0])


def footprint(go_bin: Path) -> dict:
    import common
    venv = common.VENV_PY.parent.parent
    sp = next(venv.glob("lib/python*/site-packages"))
    rt = common.RUNTIME
    py_prefix = Path(subprocess.run([str(common.VENV_PY), "-c", "import sys;print(sys.base_prefix)"],
                                    capture_output=True, text=True).stdout.strip())
    f = {"go_binary_bytes": go_bin.stat().st_size,
         "runtime_py_kib": sum(p.stat().st_size for p in rt.glob("*.py")) // 1024,
         "venv_total_kib": du_kib(venv),
         "site_packages_kib": du_kib(sp),
         "python_base_prefix": str(py_prefix), "python_base_prefix_kib": du_kib(py_prefix)}
    # what the venv holds for anthropic (lazy-imported, only for provider=anthropic) vs everything else
    for name in ("anthropic", "pydantic", "pydantic_core", "httpx2", "httpcore2", "cryptography", "google", "_pytest", "pip"):
        q = sp / name
        if q.exists():
            f[f"sp_{name}_kib"] = du_kib(q)
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=7)
    ap.add_argument("--start-runs", type=int, default=15)
    ap.add_argument("--scenario", action="append")
    ap.add_argument("--go-bin", default=str(REPO / "bin" / "gohand"))
    ap.add_argument("--skip-startup", action="store_true")
    ap.add_argument("--out", default=str(REPO / "bench" / "memory" / "results.json"))
    a = ap.parse_args()
    if not Path(a.go_bin).exists():
        subprocess.run(["make", "build"], cwd=REPO, check=True)
    res = {"env": {"platform": platform.platform(), "machine": platform.machine(),
                   "python": sys.version.split()[0], "go": subprocess.run(["go", "version"], capture_output=True, text=True).stdout.strip(),
                   "load_avg": os.getloadavg(), "runs": a.runs, "ru_maxrss_unit": "bytes" if sys.platform == "darwin" else "KiB"},
           "footprint": footprint(Path(a.go_bin)), "mem": {}, "startup": {}}
    for name in (a.scenario or list(SCENARIOS)):
        s = SCENARIOS[name]
        res["mem"][name] = {}
        for impl in ("python", "go"):
            runs = []
            for i in range(a.runs):
                r = run_mem(s, impl, a.go_bin)
                if r["rc"] != 0:
                    print(f"WARN {name}/{impl} run {i}: rc={r['rc']}", file=sys.stderr)
                runs.append(r)
            res["mem"][name][impl] = {"runs": runs, **{k: stats([r[k] for r in runs]) for k in
                                      ("agent_ps_mib", "tree_ps_mib", "wait4_maxrss_mib", "wall_s")},
                                      "requests": runs[0]["requests"], "compaction_files": runs[0]["compaction_files"],
                                      "rc": sorted({r["rc"] for r in runs})}
            m = res["mem"][name][impl]
            print(f"{name:14s} {impl:6s} agent {m['agent_ps_mib']['median']:7.1f}  tree {m['tree_ps_mib']['median']:7.1f}  "
                  f"wait4 {m['wait4_maxrss_mib']['median']:7.1f} MiB  wall {m['wall_s']['median']:.2f}s reqs {m['requests']} "
                  f"compaction_files {m['compaction_files']} rc {m['rc']}", flush=True)
    if not a.skip_startup:
        res["env"]["load_avg_before_startup"] = os.getloadavg()
        for impl in ("python", "go"):
            run_start(impl, a.go_bin)                      # discarded warm-up
            xs = [run_start(impl, a.go_bin) for _ in range(a.start_runs)]
            res["startup"][impl] = {"runs": xs, **stats(xs)}
            print(f"startup {impl}: median {res['startup'][impl]['median']*1000:.0f} ms "
                  f"min {min(xs)*1000:.0f} max {max(xs)*1000:.0f}", flush=True)
        res["env"]["load_avg_after_startup"] = os.getloadavg()
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

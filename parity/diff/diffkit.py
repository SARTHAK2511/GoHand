"""Differential runner internals: session definition, execution of one side, artifact collection, normalisation."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402

common.setup_paths()
import fakes  # noqa: E402  (Freehand's own test helpers: make_session, FakeResponses, say, call, ...)


@dataclass
class Session:
    """One scripted session. `make_server` returns a fresh fake (FakeResponses / FakeChat / FakeAnthropic: anything
    with .url, .requests, .paths, .headers and .close()). It is called once per side, so both sides see an
    identical script. `config` goes to make_session (config.json). `env` is added to the runtime's environment.
    `url_suffix` is appended to the server URL to form api_base (e.g. "/v1"). `setup(h, work)` may pre-populate the
    session or work dir (called per side). `expect_rc` is only a sanity check; the real check is Python == Go."""
    name: str
    make_server: Callable[[], Any]
    config: dict = field(default_factory=dict)
    env: dict = field(default_factory=dict)
    url_suffix: str = ""
    task: str | None = None
    setup: Callable[[Path, Path], None] | None = None
    expect_rc: int | None = None
    doc: str = ""
    # An "interface" that types into the agent (see drivers/py_drive.py, cmd/gohand-drive): $FH_DRIVE JSON, e.g.
    # {"steerable": true, "messages": [{"text": "...", "delay": 0.3}]}. None: the plain headless binaries.
    drive: dict | None = None


# ---- running one side ------------------------------------------------------------------------------------------ #
def _env(h: Path, home: Path, extra: dict) -> dict:
    env = dict(os.environ)
    env.pop("OPENAI_API_KEY", None)
    env.update(extra)
    env["FREEHAND_SESSION"] = str(h)
    env["FREEHAND_HOME"] = str(home)
    # python3 in run.sh must be the venv interpreter (the anthropic SDK lives there)
    env["PATH"] = str(common.VENV_PY.parent) + os.pathsep + env.get("PATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_side(s: Session, root: Path, impl: str, go_bin: str | None, timeout: int = 180) -> dict:
    """Run session `s` once under `root` with impl in {"python", "go"}; return the raw capture."""
    root.mkdir(parents=True, exist_ok=True)
    srv = s.make_server()
    try:
        h = fakes.make_session(root, srv.url + s.url_suffix, **s.config)
        work = root / "work"
        if s.task is not None:
            (h / "task.md").write_text(s.task)
        if s.setup:
            s.setup(h, work)
        home = root / "freehand-home"
        env = _env(h, home, s.env)
        if s.drive is not None:
            env["FH_DRIVE"] = json.dumps(s.drive)
            if impl == "python":
                driver = str(Path(__file__).resolve().parent / "drivers" / "py_drive.py")
                cmd = ["bash", "-c", 'cd "$FREEHAND_SESSION" || exit 2; mkdir -p log .state; exec python3 "$FH_DRIVER" 2>> log/stderr.log']
                env["FH_DRIVER"] = driver
            else:
                cmd = ["bash", "-c", 'cd "$FREEHAND_SESSION" || exit 2; mkdir -p log .state; exec "$GOHAND_BIN" 2>> log/stderr.log']
                env["GOHAND_BIN"] = os.environ.get("GOHAND_DRIVE_BIN") or str(Path(str(go_bin)).with_name("gohand-drive"))
        elif impl == "python":
            cmd = ["bash", str(h / "src" / "run.sh")]
        else:
            # run.sh, minus python: cd to the session, make log/.state, send stderr to log/stderr.log.
            cmd = ["bash", "-c", 'cd "$FREEHAND_SESSION" || exit 2; mkdir -p log .state; exec "$GOHAND_BIN" 2>> log/stderr.log']
            env["GOHAND_BIN"] = str(go_bin)
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
        return {"root": root, "h": h, "work": work, "rc": p.returncode, "stdout": p.stdout, "stderr": p.stderr,
                "requests": [{"path": a, "headers": b, "body": c} for a, b, c in
                             zip(srv.paths, srv.headers, srv.requests)],
                "url": srv.url}
    finally:
        srv.close()


# ---- collecting artifacts -------------------------------------------------------------------------------------- #
def _read(p: Path) -> str:
    return p.read_bytes().decode("utf-8", "replace")


def collect(s: Session, cap: dict) -> dict[str, str]:
    """name -> text. One entry per compared artifact."""
    h: Path = cap["h"]
    out: dict[str, str] = {"exit_code": str(cap["rc"]) + "\n"}
    for i, rq in enumerate(cap["requests"]):
        hdr = {k.lower(): v for k, v in rq["headers"].items() if k.lower() != "user-agent"}
        if re.fullmatch(r"\d+\.\d+\.\d+", hdr.get("x-stainless-runtime-version", "")):
            hdr["x-stainless-runtime-version"] = "<py-version>"  # A-012
        out[f"http/{i:03d}.json"] = json.dumps({"path": rq["path"], "headers": dict(sorted(hdr.items())),
                                                 "body": rq["body"]}, indent=1, ensure_ascii=False) + "\n"
    for rel in ("transcript.json", ".state/meta.json", "log/result.md", "log/journal.jsonl", "log/stderr.log",
                ".state/last_error.txt"):
        p = h / rel
        if p.exists():
            out[rel] = _read(p)
    outputs = h / "log" / "outputs"
    if outputs.is_dir():
        for p in sorted(outputs.iterdir()):
            out[f"log/outputs/{p.name}"] = _read(p)
    work: Path = cap["work"]
    if work.is_dir():
        for p in sorted(work.rglob("*")):
            if p.is_file():
                out[f"work/{p.relative_to(work).as_posix()}"] = _read(p)
    return out


# ---- normalisation: ONLY uuids, timestamps, durations, paths (see parity/ALLOWLIST.md for anything else) --------- #
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])")  # uuid4 and uuid4().hex (session_id)
ISO = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?")
# numeric fields that hold a clock reading or a duration; value replaced, key and formatting kept.
TIME_KEYS = ("ts", "t0", "t", "elapsed", "elapsed_s", "duration", "duration_s", "latency_s", "model_latency_s", "throttle_wait_s", "wall_s", "started", "finished")
TIME_FIELD = re.compile(r'("(?:' + "|".join(TIME_KEYS) + r')": ?)-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?')
# fields removed from meta.json before comparing (docs/design.md Verifier 2): value replaced by a marker.
ARCHIVE = re.compile(r"(compaction-\d{4}-)[0-9a-f]{8}")
META_SKIP = re.compile(r'("(?:src_hash|version)": ?)"[^"]*"|("(?:transcript_sha|prefix|request)": ?)"[0-9a-f]{64}"')
DURATION_TEXT = re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|seconds)\b(?=[\]\) ,.\n]|$)")


def normalise(name: str, text: str, cap: dict) -> str:
    root = str(cap["root"])
    for variant in {root, os.path.realpath(root)}:
        text = text.replace(variant, "<ROOT>")
    text = text.replace(cap["url"], "<URL>")
    text = re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:<PORT>", text)
    text = UUID.sub("<UUID>", text)
    text = ARCHIVE.sub(r"\1<ID>", text)
    text = ISO.sub("<TS>", text)
    text = TIME_FIELD.sub(r"\1<T>", text)
    text = re.sub(r"\d+(?:\.\d+)? min elapsed", "<T> min elapsed", text)
    text = re.sub(r"retrying in [0-9.e+-]+s", "retrying in <T>s", text)
    text = re.sub(r"(\[exit -?\d+, )\d+\.\ds\]", r"\1<T>s]", text)  # bash tool result tail, reaches request bodies
    text = re.sub(r"(retrying for )\d+s", r"\1<T>s", text)
    if name.endswith("last_error.txt"):
        text = "<TRACEBACK>"
    if name.endswith(("stderr.log", "harness.log")):
        text = re.sub(r"(?s)(crash:\n).*", r"\1<TRACEBACK>", text)
        text = re.sub(r"(?m)^\d\d:\d\d:\d\d ", "<HH:MM:SS> ", text)
    if name.endswith("meta.json"):
        text = META_SKIP.sub(lambda m: (m.group(1) or m.group(2)) + '"<SKIP>"', text)
    return text


def run_pair(s: Session, workdir: Path, go_bin: str | None, stub: bool) -> dict:
    """Run both sides; return {"ok": bool, "diff": str, "py": {...}, "go": {...}}."""
    import difflib
    sides = {}
    for impl in ("python", "go"):
        # equal-length dir names: the session path appears in the prompt, so content-length must not depend on the side
        cap = run_side(s, workdir / ("side_a" if impl == "python" else "side_b"), "python" if stub else impl, go_bin)
        raw = collect(s, cap)
        sides[impl] = {ARCHIVE.sub(r"\1<ID>", k): normalise(k, v, cap) for k, v in raw.items()}
        (workdir / f"{impl}.artifacts.json").write_text(json.dumps(sides[impl], indent=1, ensure_ascii=False))
    py, go = sides["python"], sides["go"]
    lines = []
    for k in sorted(set(py) | set(go)):
        if k not in py:
            lines.append(f"--- only in go: {k}\n")
        elif k not in go:
            lines.append(f"--- only in python: {k}\n")
        elif py[k] != go[k]:
            lines.extend(difflib.unified_diff(py[k].splitlines(True), go[k].splitlines(True), f"python/{k}", f"go/{k}"))
    return {"ok": not lines, "diff": "".join(lines), "artifacts": sorted(py)}

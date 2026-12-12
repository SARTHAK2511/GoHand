"""pytest plugin: run Freehand's own runtime tests against another implementation of the runtime.

Freehand's tests start the runtime in-process: `load_runtime(h).Agent(h).run()`, or as a subprocess via
`run_runner(h)` (bash src/run.sh). This plugin replaces both, before the test modules are imported:

  GOHAND_TARGET=go      (default) launch $GOHAND_BIN the way run.sh would: cd $FREEHAND_SESSION, mkdir log
                          .state, stderr appended to log/stderr.log, FREEHAND_SESSION in the environment.
  GOHAND_TARGET=python  launch the pinned Python runtime through its own run.sh (self-check of this plumbing:
                          every runtime-scoped test must pass).

Runtime-scoped test = one that reaches the runtime only through `Agent(h).run()` / `run_runner(h)` and inspects the
outcome through files and the fake servers' recordings. A test that touches any other attribute of the loaded
module or the Agent (in-process functions, `agent.start()/submit()/run_turn()`, monkeypatching module state) is
NOT runtime-scoped: the shim raises pytest.skip("in-process: ...") on the first such access. Those behaviours are
covered by golden vectors (pure functions) and the differential sessions instead. The skip reasons are listed in
parity/logs/runtime_tests.xml and summarised by parity/status.py.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

PARITY = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(PARITY))
import common  # noqa: E402

common.setup_paths()
import fakes  # noqa: E402

TARGET = os.environ.get("GOHAND_TARGET", "go")
BIN = os.environ.get("GOHAND_BIN", str(common.REPO / "bin" / "gohand"))
GO_CMD = 'cd "$FREEHAND_SESSION" || exit 2; mkdir -p log .state; exec "$GOHAND_BIN" 2>> log/stderr.log'
_real_run_runner = fakes.run_runner


def _env(h: Path) -> dict:
    env = {**os.environ, "FREEHAND_SESSION": str(h), "GOHAND_BIN": BIN, "PYTHONDONTWRITEBYTECODE": "1"}
    env["PATH"] = str(common.VENV_PY.parent) + os.pathsep + env.get("PATH", "")
    return env


def run_target(h: Path, timeout=120) -> subprocess.CompletedProcess:
    h = Path(h)
    if TARGET == "python":
        return subprocess.run(["bash", str(h / "src" / "run.sh")], env=_env(h), capture_output=True, text=True,
                              timeout=timeout)
    return subprocess.run(["bash", "-c", GO_CMD], env=_env(h), capture_output=True, text=True, timeout=timeout)


def _not_scoped(what: str):
    pytest.skip(f"in-process: uses {what}, not runtime-scoped")


class _Agent:
    """`run()` launches the binary. `start()`, `items`, `meta`, `save_transcript()` and `save_meta()` are the black-box
    way to seed a session (transcript.json + .state/meta.json) before `run()`; Python's `Agent.start()` creates the
    same two files, so the run resumes the seeded session."""

    def __init__(self, h=None):
        object.__setattr__(self, "_h", h)
        object.__setattr__(self, "items", [])
        object.__setattr__(self, "meta", {"t0": time.time()})

    def start(self):
        Path(self._h).mkdir(parents=True, exist_ok=True)
        return False

    def save_transcript(self, good=True):
        (Path(self._h) / "transcript.json").write_text(json.dumps({"items": self.items}, indent=1))

    def save_meta(self):
        d = Path(self._h) / ".state"
        d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps(self.meta, indent=1))

    def run(self):
        os.environ["FREEHAND_SESSION"] = str(self._h)
        return run_target(self._h).returncode

    def __getattr__(self, name):
        _not_scoped(f"Agent.{name}")

    def __setattr__(self, name, value):
        if name in ("items", "meta"):
            return object.__setattr__(self, name, value)
        _not_scoped(f"Agent.{name} = ...")


class _Runtime:
    def __init__(self, session):
        os.environ["FREEHAND_SESSION"] = str(session)

    def Agent(self, h=None):  # noqa: N802
        return _Agent(h)

    def __getattr__(self, name):
        _not_scoped(f"runtime.{name}")

    def __setattr__(self, name, value):
        _not_scoped(f"runtime.{name} = ...")


fakes.load_runtime = lambda session: _Runtime(session)
fakes.run_runner = run_target


# Tests in the three files that exercise Freehand's CLI/session layer, not the runtime (fail identically on Python).
NOT_RUNTIME = {
    "test_service_presets_configure_chat_sessions": "drives freehand.cli login + freehand.session.create",
    "test_runner_propagates_failure_without_restart": "replaces src/agent.py with a stub to test run.sh's exec; the Go "
                                                      "binary has no src/agent.py (run.sh semantics: exec and cd are "
                                                      "reproduced by GO_CMD)",
}


def pytest_collection_modifyitems(items):
    for item in items:
        why = NOT_RUNTIME.get(getattr(item, "originalname", None) or item.name)
        if why:
            item.add_marker(pytest.mark.skip(reason=f"not applicable to the binary: {why}"))


def pytest_report_header(config):
    return f"gohand runtime tests: target={TARGET} bin={BIN if TARGET == 'go' else 'python run.sh'}"

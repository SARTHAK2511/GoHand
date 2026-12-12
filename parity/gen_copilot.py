"""Golden vectors for internal/providers/copilot: the pinned Python runtime/copilot.py is the oracle.

Case format (see gen_golden.py): {"fn", "name", "args", "want"}. Functions:

  error [message, status|null]          -> [str(exc), exc.status]
  paths []                              -> {"storage_notice": str, "storage": str}   ("<HOME>" stands for the home dir)
  cached_status [file text | null]      -> dict
  remember [status]                     -> {"file": text, "cached": dict}
  ready [env, file text | null]         -> bool       (FREEHAND_COPILOT_PYTHON is always set: the Go port has no
                                                       interpreter of its own, see ALLOWLIST A-0xx)
  bridge [script, [[operation, data, timeout], ...]]
                                        -> [outcome, ...]   one per request on ONE Bridge, run against
                                           parity/diff/fake_copilot_bridge.py; outcome is
                                           {"result": ..., "events": [...]} or {"error": msg, "status": n, "events": [...]}
  invoke [script, operation]            -> {"result": ... | "error": ..., "status_file": text | null}
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

import common

FAKE = str(common.PARITY / "diff" / "fake_copilot_bridge.py")
ENV_KEYS = ("COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN", "FREEHAND_COPILOT_PYTHON", "FAKE_COPILOT",
            "FAKE_COPILOT_STATE", "FREEHAND_HOME")


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


class Env:
    """Isolated FREEHAND_HOME and environment for one case."""

    def __init__(self, **extra):
        self.extra = extra

    def __enter__(self):
        self.saved = {k: os.environ.get(k) for k in ENV_KEYS}
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")
        os.environ["FREEHAND_HOME"] = self.home
        os.environ["FREEHAND_COPILOT_PYTHON"] = FAKE
        os.environ["FAKE_COPILOT_STATE"] = os.path.join(self.tmp.name, "state.json")
        os.environ.update(self.extra)
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def clean(self, text):
        return text.replace(self.home, "<HOME>") if isinstance(text, str) else text


def say(text, **extra):
    return {"result": {"output": {"role": "assistant", "content": text}, "model": "m", "status": "completed", **extra}}


EV = [{"event": "response.output_text.delta", "data": {"delta": "a"}}, {"event": "x"}, {"noise": 1},
      {"event": "response.completed", "data": None}]

SCRIPTS = {
    "ok": {"calls": [say("hi")]},
    "events": {"calls": [{"events": EV, **say("done")}]},
    "error_default_status": {"calls": [{"error": "boom"}]},
    "error_status": {"calls": [{"error": "slow down", "status": 429}]},
    "error_status_str": {"calls": [{"error": "odd", "status": "503"}]},
    "error_status_zero": {"calls": [{"error": "zero", "status": 0}]},
    "error_non_string": {"calls": [{"error": {"a": [1, None]}}]},
    "error_null": {"calls": [{"error": None}]},
    "invalid_json": {"calls": [{"raw": "nope\n"}]},
    "blank_line": {"calls": [{"raw": "\n"}]},
    "non_object": {"calls": [{"raw": "[1]\n"}]},
    "non_object_string": {"calls": [{"raw": "\"s\"\n"}]},
    "exit_silently": {"calls": [{"exit": True}]},
    "exit_after_event": {"calls": [{"events": EV[:1], "exit": True}]},
    "start_exit": {"starts": [{"exit": True}], "calls": [say("x")]},
    "two_calls": {"calls": [say("one"), say("two")]},
    "restart": {"calls": [{**say("one"), "exit": True}, say("two")]},
    "error_then_ok": {"calls": [{"error": "first", "status": 500}, say("second")]},
    "timeout": {"calls": [{"sleep": 2, **say("late")}]},
    "event_resets_timeout": {"calls": [{"events": EV[:1], "sleep": 0.3, **say("ok")}]},
    "unicode": {"calls": [say("héllo 中文 \U0001f600")]},
    "result_null": {"calls": [{"result": None}]},
    "result_scalar": {"calls": [{"result": 7}]},
    "result_and_error": {"calls": [{"raw": json.dumps({"result": 1, "error": "both"}) + "\n"}]},
    "error_wins_over_events": {"calls": [{"events": EV[:1], "error": "late failure", "status": 502}]},
    "script_exhausted": {"calls": []},
    "echo": {"calls": [{"echo": True, **say("e")}]},
}

STATUS_FILES = [None, "", "{", "[]", "null", "7", '"s"', "{}", '{"authenticated": true}', '{"authenticated": false}',
                '{"authenticated": 1, "login": "octo"}', '{"authenticated": "yes", "login": null}',
                '{"authenticated": 0}', '{"authenticated": []}', '{"x": 1,}', "﻿{}", '{"a": NaN}',
                '{"login": "é"}']

STATUSES = [{}, {"authenticated": True}, {"authenticated": False, "login": "octo"}, {"authenticated": 1, "login": 5},
            {"authenticated": "x", "login": None}, {"authenticated": [], "login": ""},
            {"login": "é中", "authenticated": True, "extra": {"k": 1}}, {"authenticated": 0.0, "login": 0},
            {"authenticated": None, "login": "a b"}]

REQUESTS = {
    "call": [["call", {"model": "m", "items": [1, 2]}, 3]],
    "call_none_data": [["call", None, 3]],
    "status_op": [["status", {}, 3]],
    "echo_args": [["call", {"model": "m", "prompt": "p", "items": [{"role": "user", "content": "hi"}],
                            "tools": [{"name": "bash"}], "effort": None}, 3]],
    "operation_override": [["call", {"operation": "login", "a": "é"}, 3]],
    "seq2": [["call", {"n": 1}, 3], ["call", {"n": 2}, 3]],
    "seq3": [["call", {"n": 1}, 3], ["call", {"n": 2}, 3], ["status", {"n": 3}, 3]],
}

PAIRS = [("ok", "call"), ("ok", "call_none_data"), ("ok", "status_op"), ("events", "call"), ("events", "status_op"),
         ("error_default_status", "call"), ("error_status", "call"), ("error_status_str", "call"),
         ("error_status_zero", "call"), ("error_non_string", "call"), ("error_null", "call"),
         ("invalid_json", "call"), ("blank_line", "call"), ("non_object", "call"), ("non_object_string", "call"),
         ("exit_silently", "call"), ("exit_after_event", "call"), ("two_calls", "seq2"),
         ("error_then_ok", "seq2"), ("timeout", "call"), ("event_resets_timeout", "call"),
         ("event_resets_timeout", "status_op"), ("unicode", "call"), ("result_null", "call"),
         ("result_scalar", "call"), ("result_and_error", "call"), ("error_wins_over_events", "call"),
         ("script_exhausted", "call"), ("script_exhausted", "seq2"), ("echo", "echo_args"),
         ("echo", "operation_override"), ("two_calls", "seq3")]


def run_bridge(copilot, script, requests, timeouts=True):
    """Run `requests` on one Bridge against the fake; return one outcome per request."""
    os.environ["FAKE_COPILOT"] = json.dumps(script)
    outcomes = []
    bridge = copilot.Bridge()
    try:
        for operation, data, timeout in requests:
            events = []
            try:
                result = bridge.request(operation, data, timeout=0.6 if timeouts and script.get("calls") and
                                        any("sleep" in c for c in script["calls"]) else timeout, notify=events.append)
                outcomes.append({"result": result, "events": events})
            except copilot.CopilotError as exc:
                outcomes.append({"error": str(exc), "status": exc.status, "events": events})
    finally:
        bridge.close()
    return outcomes


def gen():
    copilot = _g().runtime_submodule("copilot")
    cases = []
    for msg, status in [("m", None), ("m", 500), ("", 0), ("é", 408), ("a\nb", 400)]:
        exc = copilot.CopilotError(msg) if status is None else copilot.CopilotError(msg, status)
        cases.append({"fn": "error", "name": f"error_{len(cases)}", "args": [msg, status], "want": [str(exc), exc.status]})
    with Env() as env:
        cases.append({"fn": "paths", "name": "paths", "args": [],
                      "want": {"storage_notice": env.clean(copilot.storage_notice()), "storage": env.clean(str(copilot.storage()))}})
    for i, text in enumerate(STATUS_FILES):
        with Env() as env:
            if text is not None:
                os.makedirs(env.home, exist_ok=True)
                Path(env.home, "copilot-status.json").write_bytes(text.encode("utf-8"))
            cases.append({"fn": "cached_status", "name": f"cached_{i}", "args": [text], "want": copilot.cached_status()})
            for envs in ({}, {"GH_TOKEN": "t"}, {"GITHUB_TOKEN": "t"}, {"COPILOT_GITHUB_TOKEN": "t"},
                         {"GH_TOKEN": ""}, {"OTHER": "x"}):
                for k, v in envs.items():
                    os.environ[k] = v
                cases.append({"fn": "ready", "name": f"ready_{i}_{'_'.join(envs) or 'none'}", "args": [envs, text],
                              "want": copilot.ready()})
                for k in envs:
                    os.environ.pop(k, None)
    for i, status in enumerate(STATUSES):
        with Env() as env:
            copilot.remember(status)
            path = Path(env.home, "copilot-status.json")
            cases.append({"fn": "remember", "name": f"remember_{i}", "args": [status],
                          "want": {"file": path.read_text(encoding="utf-8"), "cached": copilot.cached_status(),
                                   "leftover": sorted(p.name for p in path.parent.iterdir())}})
    for sname, rname in PAIRS:
        with Env():
            want = run_bridge(copilot, SCRIPTS[sname], REQUESTS[rname])
        cases.append({"fn": "bridge", "name": f"{sname}__{rname}", "args": [SCRIPTS[sname], REQUESTS[rname]], "want": want})
    results = {"login": {"authenticated": True, "login": "octo"}, "status": {"authenticated": False, "login": ""},
               "logout": {"authenticated": False}, "call": {"authenticated": True}, "other": {"x": 1}}
    for op, res in results.items():
        for fail in (False, True):
            script = {"calls": [{"error": "nope", "status": 401} if fail else {"result": res}]}
            with Env() as env:
                os.environ["FAKE_COPILOT"] = json.dumps(script)
                out = {}
                try:
                    out["result"] = copilot.invoke(op, data={"k": 1}, timeout=3)
                except copilot.CopilotError as exc:
                    out["error"], out["status"] = str(exc), exc.status
                p = Path(env.home, "copilot-status.json")
                out["status_file"] = p.read_text(encoding="utf-8") if p.exists() else None
            cases.append({"fn": "invoke", "name": f"invoke_{op}_{'fail' if fail else 'ok'}", "args": [script, op], "want": out})
    return cases

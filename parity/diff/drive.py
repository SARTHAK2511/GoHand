#!/usr/bin/env python3
"""Python half of the interactive differential sessions: drives the oracle's Agent through the calls an interface
(ui.py / control.py) makes, from a JSON plan. The Go half is `gohand drive <plan>` (internal/loop/drive.go); both
write log/drive.json, which run_diff compares. Plan: {"ops": [{"op": ..., ...}]}, see parity/diff/README.md.

Run with FREEHAND_SESSION and FREEHAND_HOME set, cwd = the session dir.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402

common.setup_paths()
from freehand import hooks  # noqa: E402
from freehand.runtime import agent as A  # noqa: E402

VOLATILE = ("retry_at",)   # wall-clock readings inside observer data (clock time + wait)
JITTERED = ("request", "stream")   # retry layers whose wait is retry_delay(): RETRY_DELAY_S * 2**n * uniform(0.9, 1.1)


def err(exc: BaseException) -> dict:
    return {"error": type(exc).__name__, "message": str(exc)}


def run_main(op: dict) -> int:
    """The headless runtime (`python3 src/agent.py`) with an interface that types into it: `steerable` is set (the
    headless run never sets it, the terminal and web interfaces do) and `messages` ([{"text", "delay"}]) are sent in
    order from a thread: wait until a steerable call is running (`agent._steer`), sleep `delay` seconds, then
    agent.queue_message(text). Twin: loop.MainWith in `gohand drive`."""
    init = A.Agent.__init__

    def typing(ag) -> None:
        for m in op.get("messages", []):
            while ag._steer is None:
                time.sleep(0.002)
            time.sleep(float(m.get("delay", 0)))
            ag.queue_message(m["text"])

    def patched(self, *args, **kwargs):
        init(self, *args, **kwargs)
        self.steerable = bool(op.get("steerable"))
        threading.Thread(target=typing, args=(self,), daemon=True).start()

    A.Agent.__init__ = patched
    return A.main()


def main() -> int:
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    root = Path(os.environ["FREEHAND_SESSION"])
    if plan["ops"] and plan["ops"][0]["op"] == "main":
        return run_main(plan["ops"][0])
    agent = A.Agent(root)
    events: list[dict] = []
    steer_calls: list[str] = []
    results: list[dict] = []
    timers: list[threading.Timer] = []

    def record(kind: str, data: dict) -> None:
        rec = {k: v for k, v in data.items() if k not in VOLATILE}
        if kind == "retry" and rec.get("layer") in JITTERED and isinstance(rec.get("wait_s"), float):
            rec["wait_s"] = "<jittered>"
        events.append({"kind": kind, "data": rec})

    for op in plan["ops"]:
        name = op["op"]
        res: dict = {"op": name}
        try:
            if name == "start":
                res["resumed"] = agent.start()
            elif name == "hooks":
                hooks.attach(agent, root, Path(agent.cfg.get("workdir") or "/app"))
            elif name == "observe":
                agent.observer = record if op.get("on", True) else None
            elif name == "observe_raises":
                def boom(kind, data):
                    raise RuntimeError("display failed")
                agent.observer = boom
            elif name == "gate":
                gate = threading.Event()
                agent.tools_gate = gate
                if op.get("closed"):
                    pass                       # never set: commands wait for it until the turn is cancelled
                elif op.get("after_ms") is None:
                    gate.set()
                else:
                    t = threading.Timer(op["after_ms"] / 1000, gate.set)
                    t.start()
                    timers.append(t)
            elif name == "no_gate":
                agent.tools_gate = None
            elif name == "steer":
                agent._steer = (lambda text: steer_calls.append(text) or True) if op.get("on", True) else None
            elif name == "queue":
                agent.queue_message(op["text"], op.get("images"))
            elif name == "unqueue":
                res["removed"] = agent.unqueue(op["text"])
            elif name == "take_pending":
                res["taken"] = [[t, im] for t, im in agent.take_pending(op.get("limit"))]
            elif name == "take_inbox":
                res["taken"] = agent.take_inbox()
            elif name == "steered":
                agent.steered(list(op["texts"]))
            elif name == "submit":
                try:
                    status, summary = agent.submit(op["text"], op.get("images"), op.get("clear_cancel", True))
                    res.update(status=status, summary=summary)
                except (A.Cancelled, A.SessionBusy) as exc:
                    res.update(err(exc))
            elif name == "queue_after":     # a message typed while a turn runs
                t = threading.Timer(op["ms"] / 1000, agent.queue_message, (op["text"], op.get("images")))
                t.start()
                timers.append(t)
            elif name == "cancel_after":
                t = threading.Timer(op["ms"] / 1000, agent.cancel)
                t.start()
                timers.append(t)
            elif name == "cancel":
                agent.cancel()
            elif name == "interrupted":
                agent.interrupted()
            elif name == "switch_api":
                agent.switch_api(op["model"], op["provider"], **(op.get("settings") or {}))
            elif name == "add_user_context":
                agent.add_user_context(op["text"])
            elif name == "sync":
                res["synced"] = agent.sync()
            elif name == "lock_conflict":
                with agent._session_lock():
                    other = A.Agent(root)
                    try:
                        other.add_user_context("must not be written")
                        res["other"] = "ran"
                    except A.SessionBusy as exc:
                        res.update(err(exc))
                    try:
                        other.submit("must not run")
                    except A.SessionBusy as exc:
                        res["submit"] = err(exc)
            elif name == "other_process":
                # another Freehand process saved this session: its transcript and, with it, its hash in meta.json
                raw = (json.dumps({"items": op["items"]}, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
                (root / "transcript.json").write_bytes(raw)
                meta = A.read_json(root / ".state" / "meta.json", {})
                meta["transcript_sha"] = A.sha(raw)
                A.write_json(root / ".state" / "meta.json", meta)
            elif name == "edit_transcript":
                raw = (json.dumps({"items": op["items"]}, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
                (root / "transcript.json").write_bytes(raw)
            elif name == "post_turn":
                hooks.run_event("post_turn", {"session": root.name, "cwd": str(agent.cfg.get("workdir") or "/app"),
                                              **op.get("payload", {})}, cwd=Path(agent.cfg.get("workdir") or "/app"))
            elif name == "finish":
                agent.finish(op.get("status", "done"), op.get("summary", ""))
            elif name == "sleep":
                time.sleep(op["ms"] / 1000)
            elif name == "state":
                res["items"] = len(agent.items)
                res["notes"] = list(agent.notes)
                res["provider"] = agent.provider.name
                res["model"] = agent.cfg.get("model")
                res["inbox"] = [[t, im] for t, im in agent._inbox]
                res["edited_pending"] = agent.edited_pending
                if op.get("cfg_keys"):
                    res["cfg"] = {k: agent.cfg.get(k) for k in op["cfg_keys"]}
            else:
                raise SystemExit(f"unknown op {name}")
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001
            res.update(err(exc))
        results.append(res)
    for t in timers:
        t.join()
    out = {"results": results, "events": events, "steer_calls": steer_calls}
    (root / "log").mkdir(exist_ok=True)
    (root / "log" / "drive.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

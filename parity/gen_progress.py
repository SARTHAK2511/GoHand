"""Golden vectors for internal/progress: scripted observe/note sequences on a fake clock."""
from __future__ import annotations

import random
import sys
import importlib


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


def gen():
    P = _g().runtime_submodule("progress")
    r = random.Random(5)
    cases = [{"fn": "constants", "name": "constants", "args": [],
              "want": {"prompt": P.PROMPT, "reminder": P.REMINDER, "silent_responses": P.SILENT_RESPONSES,
                       "silent_seconds": P.SILENT_SECONDS, "max_reminders": P.MAX_REMINDERS}}]
    texts = ["", " ", "\n\t", "\x1c", "\x1f", "hello", " x ", " ", "　", "​", "\x85", "…"]
    for i in range(400):
        start = r.choice([0.0, 100.0, 12.5, 1000.25])
        clock = [start]
        now = lambda: clock[0]
        rem = P.Reminder(now)
        ops, want = [], []
        for _ in range(r.randint(1, 40)):
            k = r.random()
            if k < 0.35:
                t = r.choice(texts)
                ops.append(["observe", t])
                rem.observe(t)
                want.append(None)
            elif k < 0.8:
                ops.append(["note"])
                want.append(rem.note())
            else:
                dt = r.choice([0.5, 1.0, 10.0, 30.0, 59.5, 60.0, 61.0, 200.0])
                ops.append(["tick", dt])
                clock[0] += dt
                want.append(None)
        want.append([rem.silent, rem.sent, rem.since])
        cases.append({"fn": "session", "name": f"s{i}", "args": [start, ops], "want": want})
    return cases

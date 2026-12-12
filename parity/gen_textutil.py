"""Golden vectors for internal/textutil: truncate_middle (agent.py) and the Python str behaviours Go must copy."""
from __future__ import annotations

import random
import sys
import importlib


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


POOL = list("abcxyz 019\n\t-_.'\"\\") + ["é", "中", "😀", "𝄞", "\x1c", "\x1f", "\x85", " ", " ", "　", "\ud800", "ß"]


def rs(r, n):
    return "".join(r.choice(POOL) for _ in range(r.randint(0, n)))


def gen():
    rt = _g().runtime_module()
    r = random.Random(77)
    cases = []
    for i in range(1200):
        text = rs(r, 60 if i % 3 else 600)
        limit = r.choice([-1, 0, 1, 2, 3, 5, 10, 20, 50, 100, 599, 600, 601, len(text), max(len(text) - 1, 1)])
        path = r.choice([None, "", "/tmp/x.txt", "é/中"])
        cases.append({"fn": "truncate_middle", "name": f"tm{i}", "args": [text, limit, path],
                      "want": rt.truncate_middle(text, limit, path)})
    for i in range(400):
        t = rs(r, 12)
        cases.append({"fn": "strip", "name": f"strip{i}", "args": [t], "want": t.strip()})
    for t in ["assistant", "user", "tool", "system", "developer", "o'neil", "ab1cd", "None", "été", "ΑΣ", "x-y_z", "",
              "ASSISTANT", "mIxEd cAsE", "ßa", "ΑΣΑ", "ΑΣ ΑΣ.", "σ"]:
        cases.append({"fn": "title", "name": f"title:{t}", "args": [t], "want": t.title()})
    vals = [None, True, False, 0, 5, -3, 2**70, 1.5, 1e16, 100.0, float("inf"), "x", "it's", 'say "hi"', "a'b\"c", "é中😀",
            "\n\t\\\x00\x7f\x80\xa0", "\ud800", [], [1, "a", None], {"a": 1, "b": [True, 1.0]}, {}, [[]], "​", " "]
    for i, v in enumerate(vals):
        cases.append({"fn": "pystr", "name": f"str{i}", "args": [v], "want": str(v)})
        cases.append({"fn": "truthy", "name": f"truthy{i}", "args": [v], "want": bool(v)})
    return cases

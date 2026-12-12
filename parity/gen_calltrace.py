"""Golden vectors for internal/calltrace: scripted sessions recorded through the real Trace with a fake clock; the
two files and the Reader's view of them are the expected output."""
from __future__ import annotations

import importlib
import json
import random
import sys
import tempfile
import types
from pathlib import Path


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


WORDS = ["hello", "é中", "😀", "line\nbreak", '"q"', "\\", " ", "<&>", "x" * 30, "", "\x00"]


def txt(r):
    return " ".join(r.choice(WORDS) for _ in range(r.randint(0, 4)))


def item(r, fmt):
    if fmt == "anthropic":
        return {"role": r.choice(["user", "assistant"]),
                "content": [{"type": "text", "text": txt(r)}] if r.random() < 0.9 else
                [{"type": "text", "text": txt(r)}, {"type": "tool_use", "id": "u1", "name": "b", "input": {"z": 1, "a": [1.5, None]}}]}
    return {"role": r.choice(["user", "assistant"]), "content": txt(r), **({"n": r.randint(0, 3)} if r.random() < 0.3 else {})}


def make_script(r):
    fmt = r.choice(["chat", "anthropic"])
    key = "messages"
    pool = [item(r, fmt) for _ in range(6)]
    conv, ops = [], []
    nreq = 0
    for _ in range(r.randint(3, 14)):
        k = r.random()
        if k < 0.45:
            kind = r.random()
            if kind < 0.5 or not conv:
                conv = conv + [r.choice(pool)]
            elif kind < 0.7:
                conv = conv[:r.randint(0, len(conv))] + [r.choice(pool)]
            elif kind < 0.8:
                conv = []
            body = {"model": r.choice(["m", "é"]), "temperature": r.choice([0, 0.5, 1.0]), key: conv,
                    "tools": [{"name": "t", "x": [1, 2]}], "stream": True}
            if r.random() < 0.15:
                body = {k2: v for k2, v in body.items() if k2 != key}
            elif r.random() < 0.15:
                body = {key: conv, **{k2: v for k2, v in body.items() if k2 != key}}
            cp = None
            if fmt == "anthropic" and conv and body.get(key) and r.random() < 0.6:
                cp = sorted(set(r.randint(0, len(conv) - 1) for _ in range(r.randint(1, 2))))
            ops.append({"op": "request", "body": body, "key": key, "turn": r.randint(0, 9), "cache_points": cp})
            nreq += 1
        elif k < 0.65 and nreq:
            n = r.randint(1, nreq)
            if r.random() < 0.6:
                fields = {"output": [item(r, fmt) for _ in range(r.randint(0, 2))],
                          "usage": {"input_tokens": r.randint(0, 99), "x": 1.5}, "latency_s": r.choice([0.25, 1.5, 0.1])}
                ops.append({"op": "response", "n": n, "ok": True, "fields": fields})
            else:
                ops.append({"op": "response", "n": n, "ok": False, "fields": {"status": 429, "error": txt(r)}})
        elif k < 0.75:
            ops.append({"op": "note", "n": r.choice([None, max(nreq, 1)]), "kind": r.choice(["summary", "refusal"]),
                        "fields": {"text": txt(r)} if r.random() < 0.6 else {"category": "c", "discarded_blocks": 2}})
        elif k < 0.85:
            old = [r.choice(pool) for _ in range(r.randint(0, 4))]
            new = old[:r.randint(0, len(old))] + [r.choice(pool) for _ in range(r.randint(0, 2))]
            ops.append({"op": "edit", "turn": r.randint(0, 5), "when": r.choice(["mid-turn", "compaction"]),
                        "old": old, "new": new})
        elif k < 0.93:
            ops.append({"op": "reopen"})
        else:
            f = r.choice(["requests.jsonl", "blobs.jsonl"])
            texts = ["\n", "garbage\n"] + (['{"n": 3, "kind": "requ', '{"h":"abc"'] if f == "requests.jsonl" else [])
            ops.append({"op": "corrupt", "file": f, "text": r.choice(texts)})
    return ops


def run(CT, ops, clock):
    ticks = iter(clock)
    CT.time = types.SimpleNamespace(time=lambda: next(ticks))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d) / "tr"
        t = CT.Trace(d)
        for o in ops:
            op = o["op"]
            if op == "request":
                t.request(o["body"], o["key"], o["turn"], o["cache_points"])
            elif op == "response":
                t.response(o["n"], o["ok"], **o["fields"])
            elif op == "note":
                t.note(o["n"], o["kind"], **o["fields"])
            elif op == "edit":
                t.edit(o["turn"], o["when"], o["old"], o["new"])
            elif op == "reopen":
                t = CT.Trace(d)
            elif op == "corrupt":
                with open(d / o["file"], "a", encoding="utf-8") as f:
                    f.write(o["text"])
        rd = CT.Reader(d)
        reader = {"bodies": {str(n): rd.body(n) for n in sorted(rd.requests)},
                  "checks": {str(n): rd.check(n) for n in sorted(rd.requests)},
                  "outputs": {str(n): rd.output(n) for n in sorted(rd.requests)},
                  "n_edits": len(rd.edits), "n_notes": len(rd.notes),
                  "n_responses": {str(n): len(v) for n, v in sorted(rd.responses.items())}}
        return {"blobs": (d / "blobs.jsonl").read_text("utf-8") if (d / "blobs.jsonl").exists() else None,
                "requests": (d / "requests.jsonl").read_text("utf-8") if (d / "requests.jsonl").exists() else None,
                "reader": reader, "n": t.n, "last": t.last}


def gen():
    CT = _g().runtime_submodule("calltrace")
    real_time = CT.time
    r = random.Random(424242)
    cases = []
    try:
        for p in ["/a/b/sessions/abc", "/a/b/sessions/abc/", "/a/b/c", "/a//b/./c", "a/sessions/x", "sessions/x", "/sessions/x",
                  "x", "/", ".", "", "/x", "rel/./path", "/h/.freehand/sessions/id-1", "/a/b/../c", "/a/sessions/é中",
                  "/sessions", "a/b/sessions/c/d"]:
            cases.append({"fn": "trace_dir", "name": f"td:{p}", "args": [p], "want": str(CT.trace_dir(Path(p)))})
        for i in range(60):
            ops = make_script(r)
            clock = [1.7e9 + i * 100 + j * r.choice([0.0004, 0.0125, 0.5, 1.0, 0.00049999, 0.0005]) for j in range(200)]
            cases.append({"fn": "session", "name": f"session{i}", "args": [ops, clock], "want": run(CT, ops, clock)})
        for i in range(40):
            items = [item(r, "anthropic") for _ in range(r.randint(1, 5))]
            pts = r.choice([None, [], sorted(set(r.randint(0, len(items) - 1) for _ in range(2)))])
            before = json.dumps(items)
            want = CT.mark_cache_points(items, pts)
            assert json.dumps(items) == before
            cases.append({"fn": "mark_cache_points", "name": f"mcp{i}", "args": [items, pts], "want": want})
    finally:
        CT.time = real_time
    return cases

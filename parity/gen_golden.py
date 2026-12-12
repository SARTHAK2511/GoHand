#!/usr/bin/env python3
"""Golden-vector generator: the pinned Python Freehand runtime is the oracle.

    parity/.venv/bin/python parity/gen_golden.py [package ...]      # default: every registered package

Each package has ONE generator function registered in GENERATORS (key = Go package name, file =
parity/golden/<key>.json). A generator returns a list of cases:

    {"fn": "<function under test>", "name": "<label>", "args": [...JSON...], "want": <JSON>}

`args`/`want` hold plain JSON (ints and floats stay distinct, NaN/Infinity allowed). Floats that must be bit-exact
are passed as 16-hex-digit strings. An expected exception is {"error": true} (message text is not compared unless a
generator records it explicitly). Go tests load vectors with internal/golden.Load(t, "<key>") and must reproduce
every `want` exactly.

To add a package in a later phase: write `gen_<pkg>()` below, call the real runtime functions (never reimplement
them: load them with runtime_module()), add it to GENERATORS, run this script, commit the JSON. Keep generators
deterministic (fixed seeds, no clocks, no env), so regenerating gives an identical file.
"""
from __future__ import annotations

import json
import math
import random
import struct
import sys
import tempfile
from pathlib import Path

import common

common.setup_paths()
common.check_pin()

_runtime = None


def runtime_module():
    """The pinned runtime's agent.py, loaded the way Freehand's own tests load it (fakes.load_runtime)."""
    global _runtime
    if _runtime is None:
        import fakes
        with tempfile.TemporaryDirectory() as d:
            _runtime = fakes.load_runtime(Path(d) / "s")
    return _runtime


def runtime_submodule(name: str):
    runtime_module()
    import importlib
    return importlib.import_module(f"freehand.runtime.{name}")


# ---- jsonx ---------------------------------------------------------------------------------------------------------- #
def _rand_string(r: random.Random) -> str:
    pool = ["a", "b", " ", "~", '"', "\\", "/", "\n", "\r", "\t", "\b", "\f", "\x00", "\x01", "\x1f", "\x7f", "\x80",
            "é", "ß", "中", "文", " ", " ", " ", "﻿", "￿", "퟿", "", "😀", "𝄞",
            "\U0010ffff", "<", ">", "&", "'"]
    s = "".join(r.choice(pool) for _ in range(r.randint(0, 12)))
    if r.random() < 0.03:
        s += r.choice(["\ud800", "\udc00", "\udfff"])      # a lone surrogate is legal in a Python str
    return s


def _rand_number(r: random.Random):
    k = r.random()
    if k < 0.3:
        return r.randint(-1000, 1000)
    if k < 0.4:
        return r.choice([2**63, 2**63 - 1, -2**63, -2**63 - 1, 10**30, -10**25, 2**64, 2**100])
    if k < 0.6:
        return r.choice([0.1, 0.5, 1.0, 100.0, -0.0, 1e16, 1e15, 1e-4, 1e-5, 1e22, 1e21, 123456789012345678.0,
                         5e-324, 1.7976931348623157e308, 2.5e-7, 1 / 3, 0.30000000000000004, 1e100, 12345.678])
    if k < 0.9:
        f = struct.unpack("<d", struct.pack("<Q", r.getrandbits(64)))[0]
        return f                                               # includes NaN/inf now and then
    return r.uniform(-1e6, 1e6)


def _rand_value(r: random.Random, depth=0):
    k = r.random()
    if depth >= 4 or k < 0.45:
        c = r.random()
        if c < 0.15:
            return None
        if c < 0.25:
            return r.random() < 0.5
        if c < 0.6:
            return _rand_number(r)
        return _rand_string(r)
    if k < 0.7:
        return [_rand_value(r, depth + 1) for _ in range(r.randint(0, 4))]
    return {_rand_string(r): _rand_value(r, depth + 1) for _ in range(r.randint(0, 4))}


def _dump_modes(v) -> dict:
    import json as j
    rt = runtime_module()
    ct = runtime_submodule("calltrace")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.json"
        try:
            indent1 = rt.write_json(p, v).decode("utf-8")      # the runtime's own indent=1 writer
        except UnicodeEncodeError:
            indent1 = None        # lone surrogate: Python crashes on the utf-8 encode; no Go equivalent is compared
    out = {
        "default": j.dumps(v),
        "noascii": j.dumps(v, ensure_ascii=False),
        "noascii_sorted": j.dumps(v, ensure_ascii=False, sort_keys=True),
        "indent1": indent1,                                      # includes the trailing newline write_json adds
        "indent1_ascii": j.dumps(v, indent=1) + "\n",
        "compact": ct._json(v),
    }
    assert out["indent1"] in (None, j.dumps(v, indent=1, ensure_ascii=False) + "\n")
    assert out["compact"] == j.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return out


LOADS_TEXTS = [
    "0", "-0", "-0.0", "1", "1.5", "1E5", "1e+5", "1e-5", "1e400", "-1e400", "1.0e0", "123456789012345678901234567890",
    "-9223372036854775808", "9223372036854775808", "0.1", "1e22", "NaN", "Infinity", "-Infinity", "null", "true",
    "false", '""', '"a"', '"\\u00e9"', '"\\ud83d\\ude00"', '"\\ud83d"', '"\\ude00"', '"\\ud83dx"', '"\\u2028"',
    '"a b"', '"\\/"', '"\\b\\f\\n\\r\\t"', '"\\x"', '"\\u12"', '"\\uZZZZ"', '"tab\there"', '"nl\nhere"',
    "[]", "{}", "[1,2,3]", " \t\n\r[1]\n ", "[1,]", "[,1]", "[1 2]", "{\"a\":1}", '{"a":1,"a":2,"b":0}',
    '{"b":1,"a":2,"b":3}', '{"a" 1}', '{a:1}', '{"a":1,}', "'x'", "", " ", "01", "1.", ".5", "+1", "-", "1e", "1e+",
    "--1", "﻿[1]", " 1", "[1]x", "[1] [2]", "nul", "True", "nan", "[NaN, Infinity, -Infinity]",
    '{"k": [1, 2.0, "x", null, true, {"z": {}}]}', "[" * 50 + "]" * 50, "[" * 5000 + "]" * 5000,
    '{"a":{"b":{"c":[1,{"d":2}]}}}', '"\\ud800\\ud800"', '"\\udc00\\ud800"', "[1e5, 1E5, 1.0E+5]", "-01", "0e0",
    "0.0000001", "123e-2", '"é中\U0001F600"', '"\x7f"', '"\u0080"',
]


def gen_jsonx():
    cases = []
    r = random.Random(20261212)
    curated = [None, True, False, 0, -1, 1, "", "x", [], {}, [[]], [{}], {"a": {}}, {"a": []}, [1, [2, [3]]],
               {"b": 1, "a": 2, "": 3, "é": 4, "Z": 5, "z": 6}, {"k": {"b": [1, {"c": None}], "a": 1.5}},
               "  ", "\x7f", "😀", {"u": " ", "e": "é", "l": "\ud800"}, 1.0, 100.0, 1e16, 1e-5, -0.0,
               [0.1, 0.2, 0.30000000000000004], float("nan"), float("inf"), -float("inf"), 2**64, -2**70,
               {"nested": [{"a": [1, 2, {"b": [3, 4]}]}, []], "empty": {}}]
    for i, v in enumerate(curated):
        cases.append({"fn": "dumps_all", "name": f"curated{i}", "args": [v], "want": _dump_modes(v)})
    for i in range(1500):
        v = _rand_value(r)
        cases.append({"fn": "dumps_all", "name": f"random{i}", "args": [v], "want": _dump_modes(v)})
    for i, t in enumerate(LOADS_TEXTS):
        try:
            want = {"ok": json.dumps(json.loads(t))}
        except (ValueError, RecursionError):
            want = {"error": True}
        cases.append({"fn": "loads", "name": f"loads{i}", "args": [t], "want": want})
    curated_f = [0.0, -0.0, 1.0, 0.1, 1e16, 1e15, 9999999999999998.0, 1e-4, 1e-5, 0.0001234, 1e22, 1e21, 5e-324,
                 1.7976931348623157e308, 123456789012345678.0, 2.5e-7, 1e100, 100.0, 12345.678, 1 / 3,
                 float("inf"), -float("inf"), float("nan"), 4.35, 0.07, 1e300, 1.5e-10, 3.0e-5]
    bits = [struct.unpack("<Q", struct.pack("<d", f))[0] for f in curated_f]
    bits += [r.getrandbits(64) for _ in range(1500)]
    bits += [struct.unpack("<Q", struct.pack("<d", 10 ** r.uniform(-10, 25)))[0] for _ in range(500)]
    for i, b in enumerate(bits):
        f = struct.unpack("<d", struct.pack("<Q", b))[0]
        cases.append({"fn": "float_repr", "name": f"float{i}", "args": [f"{b:016x}"],
                      "want": {"repr": repr(f), "json": json.dumps(f)}})
    return cases


import gen_chat  # noqa: E402  (one module per later package: parity/gen_<pkg>.py exposing gen())

GENERATORS = {
    "jsonx": gen_jsonx,
    "compaction": lambda: __import__("gen_compaction").gen(),
    "progress": lambda: __import__("gen_progress").gen(),
    "calltrace": lambda: __import__("gen_calltrace").gen(),
    "textutil": lambda: __import__("gen_textutil").gen(),
    "providers_responses": lambda: __import__("gen_responses").gen(),
    "bashtool": lambda: __import__("gen_bashtool").gen(),
    "shellenv": lambda: __import__("gen_shellenv").gen(),
    "chat": gen_chat.gen,
    "providers_anthropic": lambda: __import__("gen_providers_anthropic").gen(),
    "auth": lambda: __import__("gen_auth").gen(),
    "loop": lambda: __import__("gen_loop").gen(),
    "copilot": lambda: __import__("gen_copilot").gen(),
    "interactive": lambda: __import__("gen_interactive").gen(),
    "wsclient": lambda: __import__("gen_wsclient").gen(),
    # Later phases add: "bashtool", "shellenv", "compaction", "progress", "calltrace", "providers_responses",
    # "providers_chat", "providers_anthropic", "auth", "loop" (truncate_middle, estimate/context_tokens/fingerprint,
    # pricing/base_model/cost, retry_delay, error classification, ...). One function per package.
}


def write(name: str, cases: list) -> Path:
    common.GOLDEN.mkdir(parents=True, exist_ok=True)
    path = common.GOLDEN / f"{name}.json"
    doc = {"package": name, "upstream": common.upstream_head(), "cases": cases}
    path.write_text(json.dumps(doc, indent=1, allow_nan=True) + "\n", encoding="ascii")
    return path


def main(argv):
    names = argv or list(GENERATORS)
    for n in names:
        if n not in GENERATORS:
            sys.exit(f"unknown package {n!r}; known: {', '.join(GENERATORS)}")
        cases = GENERATORS[n]()
        p = write(n, cases)
        print(f"{n}: {len(cases)} cases -> {p.relative_to(common.REPO)}")


if __name__ == "__main__":
    main(sys.argv[1:])

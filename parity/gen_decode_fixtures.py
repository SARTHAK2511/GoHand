"""Fixtures for decoder behaviour the golden vectors do not compare: json.loads error messages (jsonx) and
jiter partial parsing of streamed tool input (providers/anthropic). Run: parity/.venv/bin/python parity/gen_decode_fixtures.py"""
import json
import pathlib
import random

from jiter import from_json

ROOT = pathlib.Path(__file__).resolve().parents[1]

DOCS = ['{"command": "echo hi > hi.txt", "timeout": 30}', '{"a": [1, 2.5, -3e2, true, false, null], "b": {"c": "d\\n\\u00e9x", "e": []}}',
        '{"cmd": "ls", "x": {"y": {"z": [ {"w": 1}, {"v": "q"} ]}}, "n": 12345678901234567890}', '{"s": "\\ud83d\\ude00 end", "k": 1.0E+5, "m": -0}',
        '[{"a": 1}, {"b": [2, 3]}]', '{"a": NaN, "b": Infinity, "c": -Infinity}', '{ "a" : 1 , "b" : "x" }']
BAD = ['{"a": 01}', '{"a" 1}', '{,', '{"a": 1,}', '[1,]', '[,1]', '{"a": "\\x"}', '{"a": "\n"}', "{'a': 1}", '{"a": tru}', '{"a": 1.}', '{"a": -}',
       '{"a": .5}', '{"a": "x"', '"abc', '', '  ', '{"a": 1 "b": 2}', '{1: 2}', '{"a": [}', '{"a": ]}', '[1 2]', '{"a":}', '{"a": +1}']


def partial_cases():
    out = []
    for d in DOCS + BAD:
        for n in range(len(d) + 1):
            t = d[:n]
            try:
                out.append({"in": t, "ok": json.dumps(from_json(t.encode(), partial_mode=True), allow_nan=True)})
            except ValueError:
                out.append({"in": t, "err": True})
    return out


def loads_cases():
    out = []
    texts = DOCS + BAD + ['"a\\u12g4"', '"a\\ud800\\u12"', '"\\u00"', '"ab\\', '"a\x01b"', '[1, "x\\', '{"k": "ab', '{"a": 1} x', '\n\n  [1,\n 2 3]', '{"é": "ü", "b" 1}']
    for d in list(texts):
        for n in range(0, len(d), 3):
            texts.append(d[:n])
    for t in texts:
        try:
            json.loads(t)
        except json.JSONDecodeError as e:
            out.append({"in": t, "msg": str(e)})
    return out


(ROOT / "internal/providers/anthropic/testdata").mkdir(exist_ok=True)
(ROOT / "internal/jsonx/testdata").mkdir(exist_ok=True)
(ROOT / "internal/providers/anthropic/testdata/partial.json").write_text(json.dumps(partial_cases(), indent=0, allow_nan=True))
(ROOT / "internal/jsonx/testdata/errors.json").write_text(json.dumps(loads_cases(), indent=0))

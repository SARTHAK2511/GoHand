"""Golden vectors for the interactive pieces of internal/loop and internal/hooks: _per_million, src_hash, hooks.py
(configured / run_event) and providers.convert as switch_api uses it.

  per_million [inp, cached, write, out]  -> the dict
  src_hash [files]                        -> sha256 hex of a dir holding files [[relpath, text], ...]
  hooks_configured [config_text]          -> [[command, timeout_s], ...]   ($FREEHAND_HOME/config.json holds config_text)
  hooks_run_event [config_text, event, payload, blocking] -> {"result": str|null, "stdin": the JSON the hook read}
  convert [items, src, dst]               -> items | null
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

import common

common.setup_paths()
common.check_pin()


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


def gen():
    A = _g().runtime_module()
    from freehand import hooks
    cases = []

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    for i, a in enumerate([(8, 0.4, 10, 40), (0.1, 0.01, 0.125, 0.5), (1.25, 0.125, 1.25, 10), (0, 0, 0, 0), (3, 0.3, 3.75, 15),
                           (2.5, 0.25, 2.5, 7.5), (1e-3, 1e3, 1e9, 3.3333)]):
        add("per_million", f"pm{i}", list(a), A._per_million(*a))

    trees = [
        [],
        [["a.txt", "A"]],
        [["a/b.txt", "inner"], ["a.txt", "outer"], ["a-b", "dash"], ["a0", "zero"]],
        [["__pycache__/x.pyc", "skip"], ["m.py", "code"], ["pkg/__pycache__/y.pyc", "skip2"], ["pkg/__init__.py", ""]],
        [["é.txt", "uni"], ["z/é/ü.txt", "deep"], ["Zed", "upper"], ["Yed", "lower2"]],
        [["x\ny", "newline in name"], ["sp ace", "s"], ["a/b/c/d/e.txt", "deep"]],
    ]
    for i, files in enumerate(trees):
        d = Path(tempfile.mkdtemp(prefix="gi_"))
        for rel, text in files:
            p = d / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode())
        (d / "emptydir").mkdir()
        add("src_hash", f"tree{i}", [files], A.src_hash(d))

    settings = [
        "", "{not json", "[]", '{"hooks": 5}', '{"hooks": ["x"]}', '{"hooks": {}}',
        '{"hooks": {"pre_bash": "  echo a  "}}',
        '{"hooks": {"pre_bash": ["a", "  ", "b ", 3, null, {"command": "c"}, {"command": " d ", "timeout_s": 3}]}}',
        '{"hooks": {"pre_bash": {"command": "single", "timeout_s": 0.2}}}',
        '{"hooks": {"pre_bash": [{"command": "t", "timeout_s": "5"}, {"command": "t", "timeout_s": "x"}, '
        '{"command": "t", "timeout_s": null}, {"command": "t", "timeout_s": true}, {"command": "t", "timeout_s": 1000},'
        ' {"command": "t", "timeout_s": -4}, {"command": "t", "timeout_s": [1]}, {"command": "t", "timeout_s": 1e400},'
        ' {"command": "t", "timeout_s": "nan"}, {"command": "t", "timeout_s": "inf"}, {"command": 7}, {"nocommand": 1}]}}',
        '{"hooks": {"pre_bash": 5}}',
        '{"hooks": {"post_bash": ["p"], "post_turn": "q", "on_session_start": {"command": "s"}}, "compaction": {"enabled": true}}',
        '{"hooks": {"pre_bash": ["kept?"]}, "compaction": 5}',
    ]
    home = tempfile.mkdtemp(prefix="gh_")
    os.environ["FREEHAND_HOME"] = home
    try:
        for i, text in enumerate(settings):
            (Path(home) / "config.json").write_text(text)
            for ev in ("pre_bash", "post_bash", "post_turn", "on_session_start", "other"):
                add("hooks_configured", f"cfg{i}/{ev}", [text, ev], [[s["command"], s["timeout_s"]] for s in hooks.configured(ev)])

        work = Path(tempfile.mkdtemp(prefix="gw_"))
        specs = [
            ('cat > stdin.json', 0), ('cat > stdin.json; echo "err text" >&2; exit 1', 1), ('echo "out text"; exit 2', 1),
            ('exit 5', 1), ('cat > stdin.json; exit 0', 1), ('echo "  padded  " >&2; echo out; exit 1', 1),
            ('python3 -c "print(\'x\'*3000)" >&2; exit 1', 1), ('kill -9 $$', 1), ('sleep 5', 1),
            ('echo ok', 0), ('exit 1', 0), ('echo é ✓ >&2; exit 4', 1),
        ]
        for i, (cmd, blocking) in enumerate(specs):
            cfg = json.dumps({"hooks": {"pre_bash": [{"command": cmd, "timeout_s": 1}], "post_turn": [{"command": cmd, "timeout_s": 1}]}})
            (Path(home) / "config.json").write_text(cfg)
            for ev in ("pre_bash", "post_turn"):
                for pay in ({"command": "ls é", "n": 1}, {}):
                    sub = work / f"w{len(cases)}"
                    sub.mkdir()
                    res = hooks.run_event(ev, dict(pay), cwd=sub, blocking=bool(blocking))
                    stdin = (sub / "stdin.json").read_text() if (sub / "stdin.json").exists() else None
                    add("hooks_run_event", f"run{i}/{ev}/{len(pay)}", [cfg, ev, pay, bool(blocking)], {"result": res, "stdin": stdin})
        # two hooks: the first non-zero exit wins when blocking, every one runs otherwise
        cfg = json.dumps({"hooks": {"pre_bash": [{"command": "echo one >> trail", "timeout_s": 1},
                                                 {"command": "echo two >&2; exit 3", "timeout_s": 1},
                                                 {"command": "echo three >> trail", "timeout_s": 1}]}})
        (Path(home) / "config.json").write_text(cfg)
        for blocking in (True, False):
            sub = work / f"two{blocking}"
            sub.mkdir()
            res = hooks.run_event("pre_bash", {"command": "x"}, cwd=sub, blocking=blocking)
            add("hooks_run_event", f"two/{blocking}", [cfg, "pre_bash", {"command": "x"}, blocking],
                {"result": res, "stdin": None, "trail": (sub / "trail").read_text() if (sub / "trail").exists() else None})
    finally:
        del os.environ["FREEHAND_HOME"]

    P = A._providers
    msg = lambda role, t: {"type": "message", "role": role, "content": [{"type": "input_text" if role == "user" else "output_text", "text": t}]}  # noqa: E731
    convs = [
        [], [msg("user", "hi")],
        [msg("user", "hi"), {"type": "reasoning", "id": "r1", "summary": [], "encrypted_content": "e"}, msg("assistant", "yo"),
         {"type": "function_call", "call_id": "c1", "name": "bash", "arguments": "{\"command\": \"ls\"}"},
         {"type": "function_call_output", "call_id": "c1", "output": "a\nb\n[exit 0, 0.0s]"}, msg("assistant", "done")],
        [{"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "[harness] note"}]}, msg("user", "x")],
        [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "look"},
                                                         {"type": "input_image", "image_url": "data:image/png;base64,AAAA"}]}],
        [{"type": "function_call", "call_id": "c2", "name": "bash", "arguments": "{}"}],
    ]
    for i, items in enumerate(convs):
        for src, dst in (("openai-responses", "openai-chat"), ("openai-responses", "openai-responses"), ("openai-responses", "bogus"),
                         ("bogus", "openai-chat"), ("openai-chat", "openai-responses"), ("openai-chat", "openai-chat")):
            add("convert", f"conv{i}/{src}/{dst}", [items, src, dst], P.convert(json.loads(json.dumps(items)), src, dst))
        chat_items = P.convert(json.loads(json.dumps(items)), "openai-responses", "openai-chat")
        add("convert", f"conv{i}/chat-roundtrip", [chat_items, "openai-chat", "openai-responses"],
            P.convert(json.loads(json.dumps(chat_items)), "openai-chat", "openai-responses"))
    return cases

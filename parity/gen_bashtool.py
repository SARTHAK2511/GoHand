"""Golden vectors for internal/bashtool: truncate_middle, utf-8 errors="replace" decoding, and the real Agent.tool_bash
(called on a stub self, so the oracle is the runtime's own code) with real commands. Placeholders in recorded output:
<T> (temp dir), <CWD> (workdir), and durations masked as `D` in "[exit N, D]"."""
from __future__ import annotations

import random
import re
import tempfile
import threading
import types
from pathlib import Path

import common

common.setup_paths()

CMD_CASES = [
    ("echo hi", None, {}),
    ("echo out; echo err >&2; echo out2", None, {}),
    ("exit 3", None, {}),
    ("false", None, {}),
    ("true", None, {}),
    ("", None, {}),
    ("   ", None, {}),
    ("printf '  \\n\\n'", None, {}),
    ("printf 'a\\xffb\\xe2\\x82c\\xed\\xa0\\x80d\\xf0\\x9f\\x98'", None, {}),
    ("printf '\\xc0\\xaf\\xf4\\x90\\x80\\x80\\xe0\\x80\\x80 ok \\xe2\\x82\\xac end'", None, {}),
    ("printf 'caf\\xc3\\xa9 \\xe2\\x80\\xa8 \\xf0\\x9f\\x98\\x80'", None, {}),
    ("printf 'no newline'", None, {}),
    ("printf 'x\\n\\n\\n'", None, {}),
    ("kill -9 $$", None, {}),
    ("kill -TERM $$", None, {}),
    ("kill -HUP $$", None, {}),
    ("sleep 5", 1, {}),
    ("sleep 5; echo never", "1", {}),
    ("echo before; sleep 5", 1.9, {}),
    ("nohup sleep 2 > /dev/null 2>&1 & echo started", None, {}),
    ("(sleep 2 &) ; echo bg", None, {}),
    ("sleep 30 & echo bgstarted; sleep 30", 1, {}),
    ("basename \"$(pwd)\"", None, {}),
    ("echo \"$FREEHAND_SESSION\"", None, {}),
    ("echo \"[${FOO-unset}]\"", None, {"shell_environment_policy": {"inherit": "none", "set": {"FOO": 7}}}),
    ("echo \"[${MY_SECRET_KEY-unset}]\"", None, {"shell_environment_policy": {"ignore_default_excludes": False}}),
    ("echo \"$ echoed\"", None, {}),
    ("echo '$ echo hi'", None, {}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": 50}),
    ("head -c 121 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": "50"}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": 0}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": -5}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": 7.9}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": "abc"}),
    ("head -c 120 /dev/zero | tr '\\0' 'a'", None, {"tool_output_max_chars": [1]}),
    ("printf 'h\\xc3\\xa9llo w\\xc3\\xb6rld \\xf0\\x9f\\x98\\x80 end'", None, {"tool_output_max_chars": 9}),
    ("head -c 3999990 /dev/zero | tr '\\0' 'b'", None, {"tool_output_max_chars": 30}),
    ("head -c 4000000 /dev/zero | tr '\\0' 'b'", None, {"tool_output_max_chars": 30}),
    ("head -c 4000001 /dev/zero | tr '\\0' 'b'", None, {"tool_output_max_chars": 30}),
    ("i=0; while [ $i -lt 300000 ]; do echo line$i; i=$((i+1)); done | head -c 5000000", None, {"tool_output_max_chars": 100}),
    ("(head -c 4500000 /dev/zero | tr '\\0' 'c'; printf '\\xe2\\x82\\xac\\xe2')", None, {"tool_output_max_chars": 0}),
    ("echo hi", None, {"bash_timeout_s": 5}),
    ("sleep 3", None, {"bash_timeout_s": 1}),
    ("sleep 3", None, {"bash_timeout_s": "1"}),
    ("echo hi", None, {"bash_timeout_s": 0}),
    ("echo hi", None, {"bash_timeout_s": None}),
    ("echo hi", None, {"bash_timeout_s": -4}),
    ("echo hi", None, {"bash_timeout_s": "x"}),
    ("echo hi", 0, {}), ("echo hi", -1, {}), ("echo hi", 86401, {}), ("echo hi", 86400, {}), ("echo hi", "abc", {}),
    ("echo hi", "", {}), ("echo hi", " 3 ", {}), ("echo hi", "1_0", {}), ("echo hi", "1e1", {}), ("echo hi", True, {}),
    ("echo hi", False, {}), ("echo hi", [1], {}), ("echo hi", {"a": 1}, {}), ("echo hi", "inf", {}),
    ("echo hi", "nan", {}), ("echo hi", float("nan"), {}), ("echo hi", float("inf"), {}), ("echo hi", -float("inf"), {}),
    ("echo hi", 1e30, {}), ("echo hi", 10 ** 30, {}), ("echo hi", 10 ** 400, {}), ("echo hi", 0.5, {}),
    ("echo hi", 2.9, {}), ("echo hi", -0.5, {}), ("echo hi", "0.9", {}), ("echo hi", "١", {}),
    ("echo hi", "x" * 300, {}), ("echo hi", ["é" * 150], {}), ("echo hi", {"k": "é" * 250}, {}),
    ("echo hi", "٣", {}), ("echo hi", "+2", {}), ("echo hi", "2.", {}), ("echo hi", ".", {}), ("echo hi", "1_", {}),
    ("echo hi", "0x10", {}), ("echo hi", "1e400", {}), ("echo hi", "-1e400", {}), ("echo hi", "Infinity", {}),
]


def _stub(tmp: Path, cfg: dict):
    rt = None
    from gen_golden import runtime_module
    rt = runtime_module()
    out = tmp / "out.txt"
    s = types.SimpleNamespace(
        tools_gate=None, cfg=cfg, h=tmp / "sess", pre_bash_hook=None, post_bash_hook=None, _cancel_lock=threading.Lock(),
        _proc=None, _cancel=threading.Event(), meta={"bash_calls": 0, "turn": 1}, out_path=lambda k: out,
        journal=lambda *a, **k: None, _check_cancel=lambda: None)
    return rt, s, out


def _norm(text: str, tmp: Path) -> str:
    text = text.replace(str(tmp), "<T>")
    out = tmp / "out.txt"
    if out.exists() and out.stat().st_size > 4_000_000:   # the omitted-bytes marker embeds the (machine specific) path length
        text = re.sub(r"\d+ chars truncated", "N chars truncated", text)
    return re.sub(r"\[exit (-?\d+), \d+\.\ds\]", r"[exit \1, D]", text)


def gen() -> list:
    from gen_golden import runtime_module
    rt = runtime_module()
    cases = []
    r = random.Random(11)
    # truncate_middle
    texts = ["", "a", "abcdef", "é" * 10, "😀" * 7, "x\ny" * 9, " " * 5, "ab\ud800cd"]
    for t in texts:
        for lim in (-1, 0, 1, 2, 3, 5, 6, 7, 10, 20, 40000):
            for path in (None, "", "/p/o.txt"):
                cases.append({"fn": "truncate_middle", "name": f"tm{len(cases)}", "args": [t, lim, path],
                              "want": rt.truncate_middle(t, lim, path)})
    pool = "aé中😀\n \t"
    for i in range(300):
        t = "".join(r.choice(pool) for _ in range(r.randint(0, 40)))
        lim = r.randint(-2, 45)
        path = r.choice([None, "/x/y.txt", ""])
        cases.append({"fn": "truncate_middle", "name": f"tmr{i}", "args": [t, lim, path], "want": rt.truncate_middle(t, lim, path)})
    # decode(errors=replace)
    fixed = [b"", b"abc", b"\xff", b"\xc3", b"\xc3\xa9", b"\xe2\x82", b"\xe2\x82\xac", b"\xe2\x28\xa1", b"\xed\xa0\x80",
             b"\xed\xbf\xbf", b"\xf0\x9f\x98", b"\xf0\x9f\x98\x80", b"\xf4\x90\x80\x80", b"\xf4\x8f\xbf\xbf", b"\xc0\x80",
             b"\xc1\xbf", b"\xe0\x80\x80", b"\xe0\x9f\xbf", b"\xe0\xa0\x80", b"\xf0\x80\x80\x80", b"\xf0\x8f\xbf\xbf",
             b"\xf5\x80\x80\x80", b"\xf8\x88\x80\x80\x80", b"\x80\x80", b"a\xe2\x82", b"\xe2\x82a", b"\xf0\x9f\x98a"]
    byte_pool = [0x41, 0x0a, 0x80, 0xbf, 0xc0, 0xc2, 0xdf, 0xe0, 0xe1, 0xed, 0xef, 0xf0, 0xf1, 0xf4, 0xf5, 0xff, 0x9f, 0xa0, 0x8f, 0x90]
    rnd = [bytes(r.choice(byte_pool) for _ in range(r.randint(0, 10))) for _ in range(2500)]
    for i, b in enumerate(fixed + rnd):
        cases.append({"fn": "decode_replace", "name": f"dec{i}", "args": [b.hex()], "want": b.decode("utf-8", errors="replace")})
    # tool_bash for real
    for i, (cmd, tmo, cfg) in enumerate(CMD_CASES):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            cfgx = dict(cfg)
            cfgx["workdir"] = str(tmp / "wd")
            _, stub, out = _stub(tmp, cfgx)
            args = {"command": cmd}
            if tmo is not None:
                args["timeout_s"] = tmo
            try:
                want = _norm(rt.Agent.tool_bash(stub, args, 0), tmp)
            except Exception:
                want = {"error": True}
        rec_cfg = dict(cfg)
        rec_cfg["workdir"] = "<CWD>"
        cases.append({"fn": "tool_bash", "name": f"bash{i}:{cmd[:30]}", "args": [args, rec_cfg], "want": want})
    # missing / null command, null timeout
    for i, args in enumerate([{}, {"command": None}, {"command": 5}, {"timeout_s": None, "command": "echo n"}]):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            _, stub, out = _stub(tmp, {"workdir": str(tmp / "wd")})
            try:
                want = _norm(rt.Agent.tool_bash(stub, args, 0), tmp)
            except Exception:
                want = {"error": True}
        cases.append({"fn": "tool_bash", "name": f"bashx{i}", "args": [args, {"workdir": "<CWD>"}], "want": want})
    return cases

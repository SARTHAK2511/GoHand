"""Golden vectors for internal/shellenv (shellenv.filter_env and the fnmatch.fnmatchcase it uses), plus the
generator of internal/pyx/upper_table.go (Python's str.upper full case mapping):  python parity/gen_shellenv.py --go-upper
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import common

common.setup_paths()


def _shellenv():
    import importlib
    return importlib.import_module("freehand.runtime.shellenv")


def _call(f, *a):
    try:
        return f(*a)
    except Exception:
        return {"error": True}


def gen() -> list:
    se = _shellenv()
    import fnmatch
    r = random.Random(7)
    cases = []
    # ---- fnmatchcase
    pats = ["*", "?", "*KEY*", "*SECRET*", "*TOKEN*", "A*", "*B", "A?C", "[abc]", "[!abc]", "[a-c]", "[]]", "[!]]", "[",
            "[a", "a[", "[]", "[!]", "[!", "[^a]", "[[]", "[a-]", "[-a]", "[a-c-e]", "[z-a]", "[a-a]", "[\\]", "[\\a]",
            "[a\\-z]", "[&&]", "[~~]", "[||]", "**", "a**b", "*a*b*", "?*?", "[a-z]*", "[A-Z_][A-Z0-9_]*", "x\\y",
            "[!a-c]x", "[a-cx-z]", "[--/]", "[*]", "[?]", "[ab-]", "\n*", "*\n", "É*", "[à-ÿ]", "ß", "[%-+]",
            "[a-c-]", "[!-]", "[!--]", "[a-b-c]"]
    names = ["", "A", "ABC", "AXC", "a", "b", "]", "[", "x", "-", "&", "~", "|", "AB\nC", "\n", "ABKEYC", "MY_KEY",
            "API_TOKEN", "PATH", "HOME", "É", "é", "SS", "ß", "x\\y", "\\", "*", "?", "z", "Z_1", "ä", "ÿ", "+", "/", "."]
    for p in pats:
        for n in names:
            cases.append({"fn": "fnmatchcase", "name": f"fn:{p!r}:{n!r}", "args": [n, p], "want": _call(fnmatch.fnmatchcase, n, p)})
    alpha = list("ab*?[]!-^\\&~|A.é\n")
    for i in range(3000):
        p = "".join(r.choice(alpha) for _ in range(r.randint(0, 7)))
        n = "".join(r.choice(list("abAé-]![\\&.\n")) for _ in range(r.randint(0, 5)))
        cases.append({"fn": "fnmatchcase", "name": f"fz{i}", "args": [n, p], "want": _call(fnmatch.fnmatchcase, n, p)})
    # ---- filter_env
    base = {"HOME": "/root", "PATH": "/usr/bin", "LANG": "C", "LC_ALL": "C", "LC_CTYPE": "C", "LOGNAME": "u", "SHELL": "/bin/sh",
            "TERM": "xterm", "TMPDIR": "/tmp", "USER": "u", "TZ": "UTC", "FREEHAND_HOME": "/f", "FREEHAND_SESSION": "/s",
            "OPENAI_API_KEY": "sk-1", "my_secret": "x", "GitHub_Token": "t", "Path": "p", "EDITOR": "vi", "ÄÖ": "u",
            "straße": "s", "KeyboardLayout": "us", "X": "1", "": "empty"}
    policies = [None, {}, [], "all", 0, {"inherit": "all"}, {"inherit": "none"}, {"inherit": "core"}, {"inherit": "CORE"},
                {"inherit": "None"}, {"inherit": "bogus"}, {"inherit": 5}, {"inherit": None}, {"inherit": ""},
                {"inherit": True}, {"inherit": ["core"]},
                {"ignore_default_excludes": False}, {"ignore_default_excludes": True}, {"ignore_default_excludes": None},
                {"ignore_default_excludes": 0}, {"ignore_default_excludes": "false"}, {"ignore_default_excludes": False, "inherit": "core"},
                {"ignore_default_excludes": False, "exclude": ["EDITOR"]}, {"exclude": ["*"]}, {"exclude": ["edi*", 5, None]},
                {"exclude": "HOME"}, {"exclude": ""}, {"exclude": {"HOME": 1, "x": 2}}, {"exclude": 5}, {"exclude": True},
                {"exclude": [[1]]}, {"include_only": ["PATH", "HOME"]}, {"include_only": ["p*"]}, {"include_only": "PATH"},
                {"include_only": []}, {"include_only": {"PATH": 1}}, {"include_only": 0}, {"include_only": 3},
                {"exclude": ["HOME"], "include_only": ["H*", "P*"]},
                {"set": {"A": "b"}}, {"set": {"A": 1, "B": 1.5, "C": True, "D": None, "E": [1, "a'b", None], "F": {"k": "v"},
                                              "G": 1e22, "H": "x"}}, {"set": {"HOME": "/new"}}, {"set": []}, {"set": None},
                {"set": ["a"]}, {"set": "x"}, {"set": 5}, {"set": {"É": "é\t\n\"'\\", "S": "it's", "T": "q\"x"}},
                {"set": {"U": [" ", "\x7f", "\x00", "\U0001f600", " ", "\ud800"]}},
                {"inherit": "none", "set": {"ONLY": "1"}}, {"inherit": "core", "exclude": ["*SHELL*"], "set": {"Z": 0}},
                {"inherit": "none", "include_only": ["x"], "set": {"y": "z"}},
                {"exclude": ["straße"]}, {"exclude": ["STRASSE"]}, {"include_only": ["STRASSE"]}, {"exclude": ["ä*"]},
                {"exclude": ["[a-z]*"]}, {"exclude": ["[!A-Z]*"]}, {"ignore_default_excludes": False, "include_only": ["*KEY*"]}]
    for i, pol in enumerate(policies):
        cases.append({"fn": "filter_env", "name": f"fe{i}", "args": [base, pol], "want": _call(se.filter_env, base, pol)})
    envs = [{}, {"A": "1"}, {"KEY": "1", "X": "2"}]
    for i, e in enumerate(envs):
        for j, pol in enumerate(policies[:30]):
            cases.append({"fn": "filter_env", "name": f"fe{i}_{j}", "args": [e, pol], "want": _call(se.filter_env, e, pol)})
    # random env and policy
    keys = ["PATH", "HOME", "KEY", "api_key", "Secret", "TOKEN_X", "a", "B", "É", "ß", "fooKEYbar", "TZ", "USER", ""]
    pw = ["*", "*KEY*", "?", "[A-Z]*", "TZ", "p*", "*ß*", "SS", "[!a]*", "h*", "É*", "é*"]
    for i in range(600):
        e = {k: str(r.randint(0, 9)) for k in r.sample(keys, r.randint(0, len(keys)))}
        pol = {}
        for key, gen_ in (("inherit", lambda: r.choice(["all", "none", "core", "NONE", 3])),
                          ("ignore_default_excludes", lambda: r.choice([True, False, None, 0])),
                          ("exclude", lambda: r.sample(pw, r.randint(0, 3))),
                          ("include_only", lambda: r.sample(pw, r.randint(0, 3))),
                          ("set", lambda: {r.choice(keys): r.choice(["v", 1, None, 2.5, [1], True])})):
            if r.random() < 0.5:
                pol[key] = gen_()
        cases.append({"fn": "filter_env", "name": f"fr{i}", "args": [e, pol], "want": _call(se.filter_env, e, pol)})
    return cases


def emit_go_upper() -> None:
    items = []
    for c in range(0x110000):
        if 0xD800 <= c <= 0xDFFF:
            continue
        ch = chr(c)
        u = ch.upper()
        if u != ch:
            items.append((c, u))
    out = ["// Code generated by parity/gen_shellenv.py --go-upper from Python's str.upper (full case mapping). DO NOT EDIT.",
           "package pyx", "", "var upperMap = map[rune]string{"]
    for c, u in items:
        out.append(f"\t0x{c:X}: {'+'.join('string(rune(0x%X))' % ord(x) for x in u)},")
    out.append("}")
    Path(common.REPO / "internal/pyx/upper_table.go").write_text("\n".join(out) + "\n")
    print(len(items), "entries")


if __name__ == "__main__":
    if "--go-upper" in sys.argv:
        emit_go_upper()

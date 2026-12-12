"""Unit tests for scripts/verify_goal.py check logic (fixtures only; no repo state, no network).
Run: parity/.venv/bin/python -m pytest -q -p no:cacheprovider scripts/test_verify_goal.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_goal as vg  # noqa: E402

PY = ["a.py::f", "a.py::C", "a.py::C.m"]
GO = {"internal/x.F", "internal/x.C", "internal/x.C.M"}
FULL = {"a.py::f": {"go": "internal/x.F"}, "a.py::C": {"go": "internal/x.C"}, "a.py::C.m": {"go": "internal/x.C.M"}}


def test_inventory_fully_mapped_passes():
    assert vg.check_inventory(PY, FULL, GO)[0]


def test_inventory_unmapped_fails():
    inv = {k: v for k, v in FULL.items() if k != "a.py::C.m"}
    ok, ev = vg.check_inventory(PY, inv, GO)
    assert not ok and "unmapped" in " ".join(ev)


def test_inventory_missing_go_target_fails():
    inv = dict(FULL, **{"a.py::f": {"go": "internal/x.Nope"}})
    assert not vg.check_inventory(PY, inv, GO)[0]


def test_inventory_pending_and_unported_fail():
    assert not vg.check_inventory(PY, dict(FULL, **{"a.py::f": {"pending": "later"}}), GO)[0]
    assert not vg.check_inventory(PY, dict(FULL, **{"a.py::f": {"unported": "n/a"}}), GO)[0]


def test_inventory_stale_entry_fails():
    assert not vg.check_inventory(PY, dict(FULL, **{"a.py::gone": {"go": "internal/x.F"}}), GO)[0]


def test_py_symbols_covers_methods_and_private(tmp_path):
    (tmp_path / "m.py").write_text("def f(): pass\ndef _g(): pass\nclass C:\n def m(self): pass\n def _p(self): pass\n"
                                   " class D:\n  def q(self): pass\n")
    assert vg.py_symbols(tmp_path) == ["m.py::f", "m.py::_g", "m.py::C", "m.py::C.m", "m.py::C._p", "m.py::C.D",
                                       "m.py::C.D.q"]


def test_wiring():
    inv = {"a.py::f": {"go": "internal/x.F"}, "a.py::g": {"go": "internal/x.G", "wire": "loop"}}
    assert not vg.check_wiring(inv, {"internal/x.F"}, set())[0]
    assert not vg.check_wiring(inv, {"internal/x.F", "internal/x.G"}, set())[0]  # loop wiring needs a loop ref
    assert vg.check_wiring(inv, {"internal/x.F", "internal/x.G"}, {"internal/x.G"})[0]


def test_wiring_dead_in_oracle():
    inv = {"a.py::f": {"go": "internal/x.F", "dead_in_oracle": "no caller"}}
    assert vg.check_wiring(inv, set(), set())[0]


def test_sessions():
    names = [f"{p}{i}" for p in vg.REQUIRED_SESSION_PREFIXES for i in range(3)]
    st = {"diff": (len(names), 0, 0)}
    assert vg.check_sessions(names, st, vg.REQUIRED_SESSION_PREFIXES, 3)[0]
    assert not vg.check_sessions(names[:-1], {"diff": (len(names) - 1, 0, 0)}, vg.REQUIRED_SESSION_PREFIXES, 3)[0]
    assert not vg.check_sessions(names, {"diff": (len(names), 1, 0)}, vg.REQUIRED_SESSION_PREFIXES, 3)[0]
    assert not vg.check_sessions(names, {"diff": (len(names) - 2, 0, 0)}, vg.REQUIRED_SESSION_PREFIXES, 3)[0]


def test_status_parse_and_skips():
    st = vg.parse_status("| differential sessions | 283 | 0 | 0 |\n| Freehand runtime tests on Go | 68 | 0 | 47 |\n**RESULT: PASS**")
    assert st["rt"] == (68, 0, 47) and st["result"] == "PASS"
    assert not vg.check_skips(st, None, 0)[0]
    assert not vg.check_skips(st, {"max": 47, "skips": {"t": "why"}}, 47)[0]  # too few justifications
    assert vg.check_skips(st, {"max": 2, "skips": {"a": "x", "b": "y"}}, 2)[0] is False  # count above max
    assert vg.check_skips({"rt": (115, 0, 0)}, None, 0)[0]


def test_gh_runs():
    run = {"headSha": "h", "status": "completed", "conclusion": "success", "createdAt": "2"}
    ub = {"parity.yml": True, "ci.yml": True}
    anc = lambda a, b: a == b
    assert vg.check_gh_runs({"parity.yml": [run], "ci.yml": [run]}, "h", anc, ub)[0]
    assert not vg.check_gh_runs({"parity.yml": [run], "ci.yml": []}, "h", anc, ub)[0]
    bad = dict(run, conclusion="failure", createdAt="3")
    assert not vg.check_gh_runs({"parity.yml": [run, bad], "ci.yml": [run]}, "h", anc, ub)[0]


def test_readme():
    good = "## Status\nAll done.\n- [x] a\n## Next\n"
    assert vg.check_readme(good, "done")[0]
    assert not vg.check_readme("## Status\n- [ ] a\n", "done")[0]
    assert not vg.check_readme(good + "still in progress", "done")[0]
    assert not vg.check_readme(good, "pending items")[0]
    bench = good.replace("## Next", "- [ ] Full Terminal-Bench 2.0 results (next)\n## Next")
    assert vg.check_readme(bench, "done")[0]  # the benchmark bullet may stay open
    assert not vg.check_readme(good.replace("## Next", "- [ ] TUI\n## Next"), "done")[0]  # port items must be ticked


def man(**kw):
    h = {"reward": 1.0, "class": "OK", "tokens": {"input": 1, "cached": 0, "output": 1}, "real_cost_usd": 1.0,
         "wall_seconds": 5.0, "metered_cost_usd": 9.0}
    m = {"generated_epoch": 100.0, "git_sha": "h", "tasks": [
        {"task": "t1", "skipped": None, "harnesses": {"freehand": dict(h), "gohand": dict(h)}},
        {"task": "t2", "skipped": "needs a GPU, not available", "harnesses": {}}]}
    m.update(kw)
    return m


def test_coverage():
    assert vg.check_coverage(man(), ["t1", "t2"], 0.5)[0]
    assert not vg.check_coverage(man(), ["t1", "t2", "t3"], 0.5)[0]
    m = man()
    del m["tasks"][0]["harnesses"]["gohand"]
    assert not vg.check_coverage(m, ["t1", "t2"], 0.5)[0]
    assert not vg.check_coverage(man(), ["t1", "t2"], 0.1)[0]  # too many skips
    assert not vg.check_coverage(None, ["t1"], 0.5)[0]


def test_failures_and_spend():
    rep = "Freehand harness-caused failures: **0**. Real GLM-5 spend: **$2.00** of budget **$100.00**"
    assert vg.check_failures(man(), rep)[0]
    m = man()
    m["tasks"][0]["harnesses"]["gohand"]["class"] = "harness-caused"
    assert not vg.check_failures(m, rep)[0]
    assert vg.check_spend(man(), rep, 100)[0]
    assert not vg.check_spend(man(), rep, 1.5)[0]
    assert not vg.check_spend(man(), "no statement", 100)[0]


def test_freshness():
    anc = lambda a, b: a == b
    assert vg.check_freshness(man(), "h", "h", 50.0, anc)[0]
    assert not vg.check_freshness(man(), "h", "h", 500.0, anc)[0]
    assert not vg.check_freshness(man(), "h", "other", 50.0, anc)[0]
    assert not vg.check_freshness(man(), "h", "h", None, anc)[0]


def test_hygiene():
    ign = {"bin/x": True}
    assert vg.check_hygiene([], ["a.go", "docs/x.md"], ign)[0]
    assert not vg.check_hygiene(["M a.go"], ["a.go"], ign)[0]
    assert not vg.check_hygiene([], ["x/backup/a.go"], ign)[0]
    assert not vg.check_hygiene([], ["a.pyc"], ign)[0]
    assert not vg.check_hygiene([], ["a.go"], {"bin/x": False})[0]


def test_identity():
    e = vg.EMAIL
    assert vg.check_identity([("h", e, e)], [("v1", "", e, e)], e, 0, [])[0]
    assert not vg.check_identity([("h", e, "x@y")], [], e, 0, [])[0]
    assert not vg.check_identity([("h", e, e)], [("v1", "", e, "x@y")], e, 0, [])[0]
    assert not vg.check_identity([("h", e, e)], [], "x@y", 0, [])[0]
    assert not vg.check_identity([("h", e, e)], [], e, 1, [])[0]
    assert not vg.check_identity([("h", e, e)], [], e, 0, ["a.md"])[0]


def test_wording():
    assert vg.check_wording({"README.md": "A fine text."})[0]
    for bad in ("This is out of scope", "Not a complete port", "to be honest", "via Portkey"):
        assert not vg.check_wording({"README.md": bad})[0]
    assert vg.check_wording({"docs/goal.md": "honest"})[0]  # the checker's own docs are skipped


def test_scope_selection():
    assert vg.in_scope("P1", "port") and vg.in_scope("R2", "port") and not vg.in_scope("B1", "port")
    assert vg.in_scope("B4", "bench") and vg.in_scope("R1", "bench") and not vg.in_scope("P3", "bench")
    assert all(vg.in_scope(c, "all") for c in ("P1", "B1", "R3"))


def test_skip_labels():
    assert vg.SKIP_LABEL["B"] == "SKIPPED (benchmark goal)" and vg.SKIP_LABEL["P"] == "SKIPPED (port goal)"
    assert not any(vg.in_scope(f"B{i}", "port") for i in range(1, 5))

"""Self-tests of the differential tooling: normalisation is narrow, and the runner detects a real difference."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diffkit  # noqa: E402

CAP = {"root": Path("/tmp/x"), "url": "http://127.0.0.1:5555"}


def n(name, text):
    return diffkit.normalise(name, text, CAP)


def test_normalises_only_volatile_things():
    assert n("a", "/tmp/x/work at http://127.0.0.1:5555/v1") == "<ROOT>/work at <URL>/v1"
    assert n("a", '{"ts": 1700000000.123, "elapsed_s": 4, "turn": 3}') == '{"ts": <T>, "elapsed_s": <T>, "turn": 3}'
    assert n("a", "id 8f055057-b754-402c-964f-4dd234cedb33 and 8f055057b754402c964f4dd234cedb33") == "id <UUID> and <UUID>"
    assert n("a", "at 2026-12-12T01:02:03.5Z") == "at <TS>"
    assert n("x/meta.json", '"version": "0.1.5", "turn": 2') == '"version": "<SKIP>", "turn": 2'
    # a 64-hex sha and ordinary numbers are untouched
    sha = "a" * 64
    assert n("a", f'"sha": "{sha}", "cost_usd": 0.0025') == f'"sha": "{sha}", "cost_usd": 0.0025'


def test_detects_a_difference(tmp_path, monkeypatch):
    s = diffkit.Session(name="t", make_server=lambda: diffkit.fakes.FakeResponses([[diffkit.fakes.say("x")]]),
                        url_suffix="/v1")
    a = diffkit.run_side(s, tmp_path / "a", "python", None)
    b = diffkit.run_side(s, tmp_path / "b", "python", None)
    ra = {k: diffkit.normalise(k, v, a) for k, v in diffkit.collect(s, a).items()}
    rb = {k: diffkit.normalise(k, v, b) for k, v in diffkit.collect(s, b).items()}
    rb["transcript.json"] = rb["transcript.json"].replace("x", "y", 1)
    assert ra["transcript.json"] != rb["transcript.json"]

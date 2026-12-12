import json

def expected():
    c = json.load(open("/tests/original_config.json"))
    lines = []; tot = 0
    for s in c["services"]:
        if s["enabled"] and s["replicas"] < 2: s["replicas"] = 2
        s2 = {}
        for k, v in s.items():
            s2["timeout_ms" if k == "timeout" else k] = v * 1000 if k == "timeout" else v
        s.clear(); s.update(s2)
        lines.append(f"{s['name']}: {'enabled' if s['enabled'] else 'disabled'} replicas={s['replicas']} timeout_ms={s['timeout_ms']}")
        tot += s["replicas"] if s["enabled"] else 0
    c["version"] = 2
    return c, "\n".join(lines + [f"total_replicas_enabled={tot}"]) + "\n"

def test_config():
    c, _ = expected()
    got = json.load(open("/app/config.json"))
    assert got == c
    assert list(got.keys()) == ["environment", "services", "version"]
    for g, e in zip(got["services"], c["services"]):
        assert list(g.keys()) == list(e.keys())

def test_format():
    txt = open("/app/config.json").read()
    assert txt.startswith('{\n  "environment"')

def test_report():
    assert open("/app/report.txt").read() == expected()[1]

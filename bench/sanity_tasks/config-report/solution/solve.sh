#!/bin/bash
python3 - <<'PY'
import json
c = json.load(open("/app/config.json"))
lines = []; tot = 0
for s in c["services"]:
    if s["enabled"] and s["replicas"] < 2: s["replicas"] = 2
    s2 = {}
    for k, v in s.items():
        if k == "timeout": s2["timeout_ms"] = v * 1000
        else: s2[k] = v
    s.clear(); s.update(s2)
    lines.append(f"{s['name']}: {'enabled' if s['enabled'] else 'disabled'} replicas={s['replicas']} timeout_ms={s['timeout_ms']}")
    if s["enabled"]: tot += s["replicas"]
c["version"] = 2
json.dump(c, open("/app/config.json", "w"), indent=2); open("/app/config.json", "a").write("\n")
open("/app/report.txt", "w").write("\n".join(lines + [f"total_replicas_enabled={tot}"]) + "\n")
PY

#!/bin/bash
cat > /app/solve.py <<'PY'
import csv
rows = list(csv.DictReader(open("/app/data.csv")))
rows.sort(key=lambda r: (-int(r["salary"]), r["name"]))
for i, r in enumerate(rows[:3], 1):
    print(f"{i}. {r['name']} ({r['dept']}) - ${int(r['salary']):,}")
PY

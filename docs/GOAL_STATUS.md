# Goal status

Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).

- commit: `b836006464955378aafcfdc7ed29718714a5fc9c`
- mode: FAST (no local make parity rerun)
- scope: port
- budget: $100.00
- **6/9 checks pass** (goal NOT met)

| ID | Result | Check |
|---|---|---|
| P1 | PASS | oracle inventory fully mapped to Go |
| P2 | PASS | mapped symbols wired into cmd/gohand |
| P3 | PASS | differential sessions for interactive features |
| P4 | FAIL | runtime tests: skips justified or zero |
| P5 | FAIL | parity green locally and on GitHub (ubuntu) |
| P6 | PASS | README/status docs say done |
| R1 | FAIL | repo hygiene |
| R2 | PASS | identity and secrets |
| R3 | PASS | wording |
| B1 | SKIPPED (benchmark goal) | every TB2 task on both harnesses or skipped with reason |
| B2 | SKIPPED (benchmark goal) | no GoHand harness-caused failures |
| B3 | SKIPPED (benchmark goal) | real spend within budget |
| B4 | SKIPPED (benchmark goal) | report newer than trials and from HEAD |

## Evidence

### P1 PASS: oracle inventory fully mapped to Go
- 315 oracle symbols, 315 inventory entries, 315 mapped to existing Go symbols

### P2 PASS: mapped symbols wired into cmd/gohand
- 315 mapped symbols checked (17 must also be referenced from internal/loop; 5 have no caller in the oracle)

### P3 PASS: differential sessions for interactive features
- sessions per prefix: observer_10, hooks_8, inbox_9, switch_api_12, tools_gate_7, ws_steer_18, copilot_19; 375 total

### P4 FAIL: runtime tests: skips justified or zero
- 47 runtime tests skipped (allowed 0)
- no allowlist parity/runtime_tests/skips.toml with justifications

### P5 FAIL: parity green locally and on GitHub (ubuntu)
- FAST: local make parity rerun skipped
- parity.yml: no run on HEAD b8360064 (push, then dispatch it)
- ci.yml: no run on HEAD b8360064 (push, then dispatch it)

### P6 PASS: README/status docs say done
- README Status: every port item ticked (only the benchmark-results bullet may be open); no 'in progress'/'pending' wording left

### R1 FAIL: repo hygiene
- working tree not clean: README.md, docs/design.md, docs/index.md, docs/parity.md, docs/status.md, parity/STATUS.md

### R2 PASS: identity and secrets
- 27 commits and 1 tags all 90795608+SARTHAK2511@users.noreply.github.com; secrets scan ok; no forbidden strings

### R3 PASS: wording
- 13 files scanned, none contain 'out of scope', 'not a complete', 'honest', 'portkey'

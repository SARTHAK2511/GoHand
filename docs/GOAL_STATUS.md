# Goal status

Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).

- commit: `a3e704b78ef3ae5fb2243e3b23d45ba84e27a222`
- mode: FAST (no local make parity rerun)
- scope: port
- budget: $100.00
- **7/9 checks pass** (goal NOT met)

| ID | Result | Check |
|---|---|---|
| P1 | PASS | oracle inventory fully mapped to Go |
| P2 | PASS | mapped symbols wired into cmd/gohand |
| P3 | PASS | differential sessions for interactive features |
| P4 | FAIL | runtime tests: skips justified or zero |
| P5 | FAIL | parity green locally and on GitHub (ubuntu) |
| P6 | PASS | README/status docs say done |
| R1 | PASS | repo hygiene |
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
- parity.yml: no run on HEAD a3e704b7 (push, then dispatch it)
- ci.yml: no run on HEAD a3e704b7 (push, then dispatch it)

### P6 PASS: README/status docs say done
- README Status: every port item ticked (only the benchmark-results bullet may be open); no 'in progress'/'pending' wording left

### R1 PASS: repo hygiene
- clean tree; 206 tracked files, none junk; ignore rules cover 6 sample paths

### R2 PASS: identity and secrets
- 28 commits and 1 tags all 90795608+SARTHAK2511@users.noreply.github.com; secrets scan ok; no forbidden strings

### R3 PASS: wording
- 13 files scanned, none contain 'out of scope', 'not a complete', 'honest', 'portkey'

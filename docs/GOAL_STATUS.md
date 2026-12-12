# Goal status

Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).

- commit: `c1e6eeb4399b6e68a9735cb9c093ebc00dae54da`
- mode: FAST (no local make parity rerun)
- scope: port
- budget: $100.00
- **5/9 checks pass** (goal NOT met)

| ID | Result | Check |
|---|---|---|
| P1 | PASS | oracle inventory fully mapped to Go |
| P2 | PASS | mapped symbols wired into cmd/gohand |
| P3 | FAIL | differential sessions for interactive features |
| P4 | FAIL | runtime tests: skips justified or zero |
| P5 | PASS | parity green locally and on GitHub (ubuntu) |
| P6 | FAIL | README/status docs say done |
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

### P3 FAIL: differential sessions for interactive features
- sessions per prefix: observer_10, hooks_8, inbox_9, switch_api_12, tools_gate_7, ws_steer_18, copilot_19; 377 total
- STATUS.md passes 375 sessions but 377 exist (stale STATUS.md; rerun make parity)

### P4 FAIL: runtime tests: skips justified or zero
- 47 runtime tests skipped (allowed 0)
- skip count 47 exceeds configured max 0
- only 45 justifications for 47 skips

### P5 PASS: parity green locally and on GitHub (ubuntu)
- FAST: local make parity rerun skipped
- parity.yml: success on c1e6eeb4
- ci.yml: success on c1e6eeb4

### P6 FAIL: README/status docs say done
- README still says 'in progress'
- docs/status.md still says 'in progress'

### R1 FAIL: repo hygiene
- working tree not clean: README.md, docs/status.md, parity/diff/sessions/interactive_cases.py, parity/runtime_tests/runtime_target.py, parity/runtime_tests/skips.toml

### R2 PASS: identity and secrets
- 30 commits and 1 tags all 90795608+SARTHAK2511@users.noreply.github.com; secrets scan ok; no forbidden strings

### R3 PASS: wording
- 13 files scanned, none contain 'out of scope', 'not a complete', 'honest', 'portkey'

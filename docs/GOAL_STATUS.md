# Goal status

Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).

- commit: `cb8ed9bbeb0371df1613841171937be9fb49bf7f`
- mode: FAST (no local make parity rerun)
- budget: $100.00
- **6/13 checks pass** (goal NOT met)

| ID | Result | Check |
|---|---|---|
| P1 | FAIL | oracle inventory fully mapped to Go |
| P2 | FAIL | mapped symbols wired into cmd/gohand |
| P3 | FAIL | differential sessions for interactive features |
| P4 | FAIL | runtime tests: skips justified or zero |
| P5 | FAIL | parity green locally and on GitHub (ubuntu) |
| P6 | FAIL | README/status docs say done |
| B1 | FAIL | every TB2 task on both harnesses or skipped with reason |
| B2 | PASS | no GoHand harness-caused failures |
| B3 | PASS | real spend within budget |
| B4 | PASS | report newer than trials and from HEAD |
| R1 | PASS | repo hygiene |
| R2 | PASS | identity and secrets |
| R3 | PASS | wording |

## Evidence

### P1 FAIL: oracle inventory fully mapped to Go
- 315 oracle symbols, 315 inventory entries, 237 mapped to existing Go symbols
- 78 pending: agent.py::_per_million, agent.py::src_hash, agent.py::truncate_middle, agent.py::connection_failure, agent.py::network_error, agent.py::Agent.observe, agent.py::Agent.queue_message, agent.py::Agent.steered ...

### P2 FAIL: mapped symbols wired into cmd/gohand
- 237 mapped symbols checked (15 must also be referenced from internal/loop)
- 35 not wired: agent.py::strip_image_parts->internal/loop.StripImageParts (not reachable from cmd/gohand); agent.py::strip_reasoning_items->internal/loop.StripReasoningItems (not reachable from cmd/gohand); agent.py::dev_message->internal/loop.devMessage (not reachable from cmd/gohand); agent.py::user_message->internal/loop.userMessage (not reachable from cmd/gohand); agent.py::Agent.reset_cancel->internal/loop.Agent.resetCancel (not reachable from cmd/gohand); agent.py::Agent.cancel->internal/loop.Agent.Cancel (not reachable from cmd/gohand) ...

### P3 FAIL: differential sessions for interactive features
- sessions per prefix: observer_0, hooks_0, inbox_0, switch_api_0, tools_gate_0, ws_steer_0, copilot_0; 283 total
- observer_* has 0 sessions (< 3)
- hooks_* has 0 sessions (< 3)
- inbox_* has 0 sessions (< 3)
- switch_api_* has 0 sessions (< 3)
- tools_gate_* has 0 sessions (< 3)
- ws_steer_* has 0 sessions (< 3)
- copilot_* has 0 sessions (< 3)

### P4 FAIL: runtime tests: skips justified or zero
- 47 runtime tests skipped (allowed 0)
- no allowlist parity/runtime_tests/skips.toml with justifications

### P5 FAIL: parity green locally and on GitHub (ubuntu)
- FAST: local make parity rerun skipped
- parity.yml: no run on HEAD cb8ed9bb (push, then dispatch it)
- ci.yml: no run on HEAD cb8ed9bb (push, then dispatch it)

### P6 FAIL: README/status docs say done
- 3 unchecked box(es) in README Status
- README still says 'in progress'
- README still says 'still being ported'
- README still says 'still in progress'
- docs/status.md still says 'in progress'
- docs/status.md still says 'still in progress'
- README has unchecked boxes

### B1 FAIL: every TB2 task on both harnesses or skipped with reason
- 89 dataset tasks: 5 run on both harnesses, 0 skipped with reason
- 84 tasks not run on both harnesses: adaptive-rejection-sampler(none), bn-fit-modify(none), break-filter-js-from-html(none), build-cython-ext(none), build-pmars(none), build-pov-ray(none) ...

### B2 PASS: no GoHand harness-caused failures
- GoHand harness-caused failures: 0; Freehand harness-caused failures: 0

### B3 PASS: real spend within budget
- real GLM-5 cost $2.21 of budget $100.00 (flat status-line meter $22.56, not used)

### B4 PASS: report newer than trials and from HEAD
- report generated after the newest trial
- report sha 7b44706e matches HEAD (docs-only difference)

### R1 PASS: repo hygiene
- clean tree; 170 tracked files, none junk; ignore rules cover 6 sample paths

### R2 PASS: identity and secrets
- 12 commits and 1 tags all 90795608+SARTHAK2511@users.noreply.github.com; secrets scan ok; no forbidden strings

### R3 PASS: wording
- 12 files scanned, none contain 'out of scope', 'not a complete', 'honest', 'portkey'

# Goal status

Written by `make verify-goal` (scripts/verify_goal.py); do not edit. How to read it: [goal.md](goal.md).

- commit: `4476e0b1e3a7a2f10a71b77460dbf251d8f3cfe8`
- mode: FAST (no local make parity rerun)
- scope: port
- budget: $100.00
- **4/9 checks pass** (goal NOT met)

| ID | Result | Check |
|---|---|---|
| P1 | PASS | oracle inventory fully mapped to Go |
| P2 | FAIL | mapped symbols wired into cmd/gohand |
| P3 | FAIL | differential sessions for interactive features |
| P4 | FAIL | runtime tests: skips justified or zero |
| P5 | FAIL | parity green locally and on GitHub (ubuntu) |
| P6 | FAIL | README/status docs say done |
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

### P2 FAIL: mapped symbols wired into cmd/gohand
- 315 mapped symbols checked (29 must also be referenced from internal/loop)
- 32 not wired: agent.py::strip_image_parts->internal/loop.StripImageParts (not reachable from cmd/gohand); agent.py::strip_reasoning_items->internal/loop.StripReasoningItems (not reachable from cmd/gohand); agent.py::dev_message->internal/loop.devMessage (not reachable from cmd/gohand); agent.py::user_message->internal/loop.userMessage (not reachable from cmd/gohand); auth.py::jwt_claims->internal/auth.JWTClaims (not reachable from cmd/gohand); auth.py::get_json->internal/auth.GetJSON (not reachable from cmd/gohand) ...

### P3 FAIL: differential sessions for interactive features
- sessions per prefix: observer_10, hooks_8, inbox_9, switch_api_12, tools_gate_7, ws_steer_18, copilot_19; 375 total
- ws_steer_* failing: ws_steer_connect_refused
- 1 differential sessions fail in STATUS.md
- STATUS.md passes 374 sessions but 375 exist (stale STATUS.md; rerun make parity)

### P4 FAIL: runtime tests: skips justified or zero
- 47 runtime tests skipped (allowed 0)
- no allowlist parity/runtime_tests/skips.toml with justifications

### P5 FAIL: parity green locally and on GitHub (ubuntu)
- FAST: local make parity rerun skipped
- parity.yml: no run on HEAD 4476e0b1 (push, then dispatch it)
- ci.yml: no run on HEAD 4476e0b1 (push, then dispatch it)

### P6 FAIL: README/status docs say done
- 3 unchecked port box(es) in README Status: Copilot provider; Observer, hooks, inbox, `switch_api`, tools gate, Resp; TUI, web, desktop, ACP, MCP
- README still says 'in progress'
- README still says 'still being ported'
- README still says 'still in progress'
- docs/status.md still says 'in progress'
- docs/status.md still says 'still in progress'
- README has unchecked boxes

### R1 PASS: repo hygiene
- clean tree; 205 tracked files, none junk; ignore rules cover 6 sample paths

### R2 PASS: identity and secrets
- 26 commits and 1 tags all 90795608+SARTHAK2511@users.noreply.github.com; secrets scan ok; no forbidden strings

### R3 PASS: wording
- 13 files scanned, none contain 'out of scope', 'not a complete', 'honest', 'portkey'

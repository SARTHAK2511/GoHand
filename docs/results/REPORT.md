# gohand vs Freehand on Terminal-Bench 4 and custom sanity tasks

Generated 2026-12-12 18:54 by `bench/report.py` from `jobs` job dirs at commit `7b44706e902c74db1afa880c6d8974b2ce757533`.

## Configuration

- Harbor 0.22.0; Terminal-Bench 4 dataset 4.0.0; one trial per task, `-n 1` (one trial at a time)
- Model: GLM-5 (`zai.glm-5`) through an OpenAI-compatible chat endpoint (Freehand's `openai-chat` provider)
- Agent timeout multiplier 0.125 (1 h cap); verifier timeout multiplier 3 (added after the oracle verifier hit its 300 s cap under CPU contention; identical for both harnesses)
- `max_cost_usd=15` per trial on the flat status-line meter (about $1.50 of real GLM-5 spend; raised after a run capped at 1.2 stopped agents too early to be informative) (the agent stops itself when its own metered cost reaches it)
- Docker credential-helper workaround: `DOCKER_CONFIG` pointing at a credential-free config dir (Docker Desktop's helper hangs on this Mac; public pulls need no creds)
- Original 5 TB4 tasks: `photonic-waveguide-routing`, `music-harmony`, `foodstuff-beta-activity`, `bun-sourcemap-leak`, `cargo-flight-dispatch` (Terminal-Bench 4 (hard tasks picked for low local load))
- Sanity tasks (custom, NOT Terminal-Bench): `config-report`, `csv-top3`, `fix-inventory`, `shell-spec` (4 small custom Harbor tasks in `bench/sanity_tasks/` (pytest verifiers, reference solutions validated with Harbor's oracle agent); written to show the agent works end to end on tasks the model can solve)
- Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): `cobol-modernization`, `fix-git`, `overfull-hbox`, `prove-plus-comm`, `openssl-selfsigned-cert` (5 Terminal-Bench 2.0 tasks (`bench/tasks_tb2.txt`: the 4 easy tasks plus 1 medium). The 56.2% is Z.ai's published number with a different harness (Terminus-2) on all of TB 2.0; shown as context only, NOT comparable to this 5-task, one-trial-each run)
- Harnesses: Python Freehand (`freehand.integrations.harbor:FreehandAgent`, pinned upstream 67a9683) and gohand (`bench/adapter.py:GoHandAgent`, Go binary)

## Cost basis

- Headline cost is recomputed from token counts at GLM-5 on Amazon Bedrock list price (standard mode): **$1.00 / 1M input, $3.20 / 1M output**.
- Source (verified 2026-12-12): the [AWS Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) (GLM 5, Standard tier, US East/US West: $1.00 in / $3.20 out per 1M) (which agrees with the Z.ai list below). Z.ai's [own price list](https://docs.z.ai/guides/overview/pricing) for GLM-5 is also $1 / $3.20 (cached input $0.20).
- Bedrock lists no cached-input price for GLM-5 (Z.ai's own API lists $0.20); cached tokens are billed at the input price here (upper bound).
- "Metered" is the agent's own status-line cost from the adapter's flat $10 / $1 / $50 pricing. It drives `max_cost_usd` and is shown only as an upper-bound sanity figure. Upstream Freehand pins these flat rates for benchmark runs on purpose (agent.py PRICING comment: 'Benchmark runs pin flat ... rates instead (integrations/harbor.py)'); they are the prices the model sees in its status line, not a billing figure, and overriding them (`pricing_per_token`) would change the prompt and break equivalence with upstream's benchmark setup. Its flat pricing is not the real provider price (it is a generic adapter setting, far above GLM-5's list price), so the <$20 budget is judged on the real price-based cost, with a conservative worst case alongside.

## Per-task results

## Original 5 TB4 tasks

### Original 5 TB4 tasks: freehand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| photonic-waveguide-routing | FAIL | model-failure | 13m24s | 1,163,016 | 0 | 77,575 | $15.51 | $1.41 |
| music-harmony | FAIL | model-failure | 1m45s | 372,127 | 0 | 1,441 | $3.79 | $0.38 |
| foodstuff-beta-activity | FAIL | model-failure | 4m35s | 457,434 | 0 | 24,201 | $5.78 | $0.53 |
| bun-sourcemap-leak | FAIL | model-failure | 2m41s | 507,020 | 0 | 11,120 | $5.63 | $0.54 |
| cargo-flight-dispatch | FAIL | model-failure | 2m16s | 313,460 | 0 | 9,711 | $3.62 | $0.34 |

### Original 5 TB4 tasks: gohand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| photonic-waveguide-routing | FAIL | model-failure | 15m31s | 1,181,131 | 0 | 70,299 | $15.33 | $1.41 |
| music-harmony | FAIL | model-failure | 5m18s | 1,437,170 | 0 | 13,820 | $15.06 | $1.48 |
| foodstuff-beta-activity | FAIL | model-failure | 6m06s | 1,057,386 | 0 | 20,665 | $11.61 | $1.12 |
| bun-sourcemap-leak | FAIL | model-failure | 2m15s | 494,463 | 0 | 9,280 | $5.41 | $0.52 |
| cargo-flight-dispatch | FAIL | model-failure | 3m43s | 516,673 | 0 | 22,344 | $6.28 | $0.59 |

## Sanity tasks (custom, NOT Terminal-Bench)

### Sanity tasks (custom, NOT Terminal-Bench): freehand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| config-report | PASS | OK | 0m44s | 6,541 | 0 | 787 | $0.10 | $0.01 |
| csv-top3 | PASS | OK | 0m35s | 5,300 | 0 | 327 | $0.07 | $0.01 |
| fix-inventory | PASS | OK | 0m47s | 12,493 | 0 | 881 | $0.17 | $0.02 |
| shell-spec | PASS | OK | 1m05s | 37,461 | 0 | 707 | $0.41 | $0.04 |

### Sanity tasks (custom, NOT Terminal-Bench): gohand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| config-report | PASS | OK | 0m52s | 6,477 | 0 | 806 | $0.11 | $0.01 |
| csv-top3 | PASS | OK | 0m41s | 7,912 | 0 | 420 | $0.10 | $0.01 |
| fix-inventory | PASS | OK | 0m43s | 12,531 | 0 | 908 | $0.17 | $0.02 |
| shell-spec | PASS | OK | 1m06s | 8,737 | 0 | 657 | $0.12 | $0.01 |

## Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2)

### Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): freehand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| cobol-modernization | PASS | OK | 1m28s | 209,138 | 0 | 4,666 | $2.32 | $0.22 |
| fix-git | PASS | OK | 0m46s | 33,716 | 0 | 1,128 | $0.39 | $0.04 |
| overfull-hbox | FAIL | model-failure | 2m35s | 206,474 | 0 | 1,752 | $2.15 | $0.21 |
| prove-plus-comm | FAIL | model-failure | 0m59s | 9,710 | 0 | 764 | $0.14 | $0.01 |
| openssl-selfsigned-cert | FAIL | model-failure | 0m54s | 22,543 | 0 | 1,418 | $0.30 | $0.03 |

### Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): gohand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| cobol-modernization | PASS | OK | 1m17s | 104,295 | 0 | 4,797 | $1.28 | $0.12 |
| fix-git | PASS | OK | 0m42s | 31,966 | 0 | 882 | $0.36 | $0.03 |
| overfull-hbox | FAIL | model-failure | 3m46s | 1,472,531 | 0 | 7,528 | $15.10 | $1.50 |
| prove-plus-comm | FAIL | model-failure | 4m05s | 20,246 | 0 | 1,250 | $0.26 | $0.02 |
| openssl-selfsigned-cert | PASS | OK | 0m58s | 17,778 | 0 | 1,344 | $0.24 | $0.02 |

## Accuracy and spend

| Section | Harness | Tasks run | Passed | Accuracy | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|
| Original 5 TB4 tasks | freehand | 5/5 | 0 | 0/5 = 0% | $34.33 | $3.21 |
| Original 5 TB4 tasks | gohand | 5/5 | 0 | 0/5 = 0% | $53.69 | $5.12 |
| Sanity tasks (custom, NOT Terminal-Bench) | freehand | 4/4 | 4 | 4/4 = 100% | $0.75 | $0.07 |
| Sanity tasks (custom, NOT Terminal-Bench) | gohand | 4/4 | 4 | 4/4 = 100% | $0.50 | $0.04 |
| Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2) | freehand | 5/5 | 2 | 2/5 = 40% | $5.30 | $0.51 |
| Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2) | gohand | 5/5 | 3 | 3/5 = 60% | $17.26 | $1.70 |

Total spend across ALL sections, both harnesses:
- (a) Real GLM-5 price-based cost ($1.00 / $3.20 per 1M, cached billed as input): **$10.66**. This is the cost basis. (The original-5 section was budgeted against $20; the later sections were each budgeted at about $8 of additional real spend.)
- (b) Agents' flat status-line meter ($10 / $1 / $50 adapter pricing; not the real provider price), upper-bound sanity figure: $111.83.
- Worst case, every token billed at 3x the verified price: $31.98.

## Harness-caused failures

Each trial is classified as OK (reward 1), model-failure (reward 0 from a clean run, including the agent's own 1 h or max-cost stop), or harness-caused (setup/install error, binary crash, non-zero agent exit, missing meta.json, Docker/verifier/infrastructure exception, no reward).

### Original 5 TB4 tasks: freehand

- `photonic-waveguide-routing` (`photonic-waveguide-routing__fxRYgVb`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 06:02:16 turn 28 | context 75,848 tokens | total in 1,086,324 (cached 0) out 73,468 | $14.54 | 10.5 min elapsed | 1 tool calls | 86 items / 06:02:52 turn 29 | context 76,692 tokens | total in 1,163,016 (cached 0) out 77,575 | $15.51 | 11.1 min elapsed | 1 tool calls | 89 items / 06:02:52 finished: stopped_max_cost after 29 turns, $15.51
- `music-harmony` (`music-harmony__hu7SfSn`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 06:05:57 turn 12 | context 45,156 tokens | total in 323,588 (cached 0) out 1,124 | $3.29 | 0.7 min elapsed | 1 tool calls | 39 items / 06:06:05 turn 13 | context 48,539 tokens | total in 372,127 (cached 0) out 1,441 | $3.79 | 0.8 min elapsed | 0 tool calls | 41 items / 06:06:05 finished: done after 13 turns, $3.79
- `foodstuff-beta-activity` (`foodstuff-beta-activity__qPANcEF`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 06:10:50 turn 27 | context 34,710 tokens | total in 422,565 (cached 0) out 23,843 | $5.42 | 3.7 min elapsed | 1 tool calls | 82 items / 06:10:54 turn 28 | context 34,869 tokens | total in 457,434 (cached 0) out 24,201 | $5.78 | 3.8 min elapsed | 0 tool calls | 84 items / 06:10:54 finished: done after 28 turns, $5.78
- `bun-sourcemap-leak` (`bun-sourcemap-leak__Kterv59`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 06:13:35 turn 41 | context 21,151 tokens | total in 483,174 (cached 0) out 10,750 | $5.37 | 1.7 min elapsed | 1 tool calls | 124 items / 06:13:38 turn 42 | context 23,846 tokens | total in 507,020 (cached 0) out 11,120 | $5.63 | 1.7 min elapsed | 0 tool calls | 126 items / 06:13:38 finished: done after 42 turns, $5.63
- `cargo-flight-dispatch` (`cargo-flight-dispatch__2xvZ2Xf`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 06:15:59 turn 21 | context 21,267 tokens | total in 291,263 (cached 0) out 9,202 | $3.37 | 1.4 min elapsed | 1 tool calls | 70 items / 06:16:03 turn 22 | context 22,197 tokens | total in 313,460 (cached 0) out 9,711 | $3.62 | 1.5 min elapsed | 0 tool calls | 72 items / 06:16:03 finished: done after 22 turns, $3.62

### Original 5 TB4 tasks: gohand

- `photonic-waveguide-routing` (`photonic-waveguide-routing__8JJaQfN`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 06:30:47 turn 27 | context 81,733 tokens | total in 1,096,375 (cached 0) out 67,438 | $14.34 | 13.9 min elapsed | 1 tool calls | 82 items / 06:31:14 turn 28 | context 84,756 tokens | total in 1,181,131 (cached 0) out 70,299 | $15.33 | 14.4 min elapsed | 1 tool calls | 85 items / 06:31:14 finished: stopped_max_cost after 28 turns, $15.33
- `music-harmony` (`music-harmony__yJc6EWv`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 06:37:07 turn 30 | context 73,268 tokens | total in 1,361,675 (cached 0) out 12,819 | $14.26 | 4.6 min elapsed | 1 tool calls | 91 items / 06:37:16 turn 31 | context 75,495 tokens | total in 1,437,170 (cached 0) out 13,820 | $15.06 | 4.8 min elapsed | 1 tool calls | 94 items / 06:37:16 finished: stopped_max_cost after 31 turns, $15.06
- `foodstuff-beta-activity` (`foodstuff-beta-activity__Lt6Fubw`): **model-failure** (agent stopped: done) - reward=0.0; exit=0; meta.status=done; exception=none; stderr tail: 06:43:23 turn 36 | context 47,345 tokens | total in 1,009,883 (cached 0) out 20,298 | $11.11 | 5.5 min elapsed | 1 tool calls | 109 items / 06:43:26 turn 37 | context 47,503 tokens | total in 1,057,386 (cached 0) out 20,665 | $11.61 | 5.5 min elapsed | 0 tool calls | 111 items / 06:43:26 finished: done after 37 turns, $11.61
- `bun-sourcemap-leak` (`bun-sourcemap-leak__wvP77UH`): **model-failure** (agent stopped: done) - reward=0.0; exit=0; meta.status=done; exception=none; stderr tail: 06:45:44 turn 37 | context 21,945 tokens | total in 472,135 (cached 0) out 8,940 | $5.17 | 1.6 min elapsed | 1 tool calls | 141 items / 06:45:47 turn 38 | context 22,328 tokens | total in 494,463 (cached 0) out 9,280 | $5.41 | 1.6 min elapsed | 0 tool calls | 143 items / 06:45:47 finished: done after 38 turns, $5.41
- `cargo-flight-dispatch` (`cargo-flight-dispatch__MB6gFv7`): **model-failure** (agent stopped: done) - reward=0.0; exit=0; meta.status=done; exception=none; stderr tail: 06:49:29 turn 22 | context 38,336 tokens | total in 477,671 (cached 0) out 21,843 | $5.87 | 3.0 min elapsed | 1 tool calls | 72 items / 06:49:34 turn 23 | context 39,002 tokens | total in 516,673 (cached 0) out 22,344 | $6.28 | 3.1 min elapsed | 0 tool calls | 74 items / 06:49:34 finished: done after 23 turns, $6.28

### Sanity tasks (custom, NOT Terminal-Bench): freehand

- `config-report` (`config-report__nw8EjZw`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none
- `csv-top3` (`csv-top3__CQmSZF7`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none
- `fix-inventory` (`fix-inventory__PbzX4aZ`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none
- `shell-spec` (`shell-spec__D3K5XDU`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none

### Sanity tasks (custom, NOT Terminal-Bench): gohand

- `config-report` (`config-report__NUJNY4i`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none
- `csv-top3` (`csv-top3__hDv8AbH`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none
- `fix-inventory` (`fix-inventory__CM8ixJU`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none
- `shell-spec` (`shell-spec__drFiuK8`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none

### Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): freehand

- `cobol-modernization` (`cobol-modernization__XC7rabQ`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none
- `fix-git` (`fix-git__RhioHZW`): **OK** (agent stopped: done) - reward=1.0; exit=n/a; meta.status=done; exception=none
- `overfull-hbox` (`overfull-hbox__mkEy7dx`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 08:53:59 turn 23 | context 12,313 tokens | total in 194,001 (cached 0) out 1,501 | $2.02 | 0.4 min elapsed | 1 tool calls | 72 items / 08:54:01 turn 24 | context 12,473 tokens | total in 206,474 (cached 0) out 1,752 | $2.15 | 0.4 min elapsed | 0 tool calls | 74 items / 08:54:01 finished: done after 24 turns, $2.15
- `prove-plus-comm` (`prove-plus-comm__S8GBkDe`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 08:56:03 turn 6 | context 1,820 tokens | total in 7,765 (cached 0) out 558 | $0.11 | 0.1 min elapsed | 1 tool calls | 19 items / 08:56:05 turn 7 | context 1,945 tokens | total in 9,710 (cached 0) out 764 | $0.14 | 0.2 min elapsed | 0 tool calls | 21 items / 08:56:05 finished: done after 7 turns, $0.14
- `openssl-selfsigned-cert` (`openssl-selfsigned-cert__4b85y7w`): **model-failure** (agent stopped: done) - reward=0.0; exit=n/a; meta.status=done; exception=none; stderr tail: 08:57:26 turn 10 | context 3,276 tokens | total in 19,005 (cached 0) out 1,162 | $0.25 | 0.3 min elapsed | 1 tool calls | 31 items / 08:57:28 turn 11 | context 3,538 tokens | total in 22,543 (cached 0) out 1,418 | $0.30 | 0.4 min elapsed | 0 tool calls | 33 items / 08:57:28 finished: done after 11 turns, $0.30

### Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): gohand

- `cobol-modernization` (`cobol-modernization__WR9UAu6`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none
- `fix-git` (`fix-git__wWqaNyf`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none
- `overfull-hbox` (`overfull-hbox__ckxQVJV`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 09:02:36 turn 72 | context 35,143 tokens | total in 1,437,249 (cached 0) out 7,471 | $14.75 | 2.1 min elapsed | 1 tool calls | 220 items / 09:02:37 turn 73 | context 35,282 tokens | total in 1,472,531 (cached 0) out 7,528 | $15.10 | 2.1 min elapsed | 1 tool calls | 223 items / 09:02:37 finished: stopped_max_cost after 73 turns, $15.10
- `prove-plus-comm` (`prove-plus-comm__ReRpA7X`): **model-failure** (agent stopped: done) - reward=0.0; exit=0; meta.status=done; exception=none; stderr tail: 09:04:42 turn 10 | context 2,653 tokens | total in 17,222 (cached 0) out 1,044 | $0.22 | 0.2 min elapsed | 1 tool calls | 31 items / 09:04:44 turn 11 | context 3,024 tokens | total in 20,246 (cached 0) out 1,250 | $0.26 | 0.2 min elapsed | 0 tool calls | 33 items / 09:04:44 finished: done after 11 turns, $0.26
- `openssl-selfsigned-cert` (`openssl-selfsigned-cert__J7qNbNH`): **OK** (agent stopped: done) - reward=1.0; exit=0; meta.status=done; exception=none

## Verdict

**gohand had ZERO harness-caused failures across 14 trials in all sections.** (Freehand harness-caused failures: 0.)

- Original 5 TB4 tasks: freehand 0/5 passed; gohand 0/5 passed
- Sanity tasks (custom, NOT Terminal-Bench): freehand 4/4 passed; gohand 4/4 passed
- Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2): freehand 2/5 passed; gohand 3/5 passed

## Deviations and caveats

- CA bundle injection: `bun-sourcemap-leak`'s task image has no usable CA bundle, so HTTPS to the model endpoint first failed with a certificate verification error (python: `CERTIFICATE_VERIFY_FAILED`; Go: `x509: certificate signed by unknown authority`) before any model call, for both harnesses (meta.status=error, model_calls=0). To restore the original task list, both harnesses now upload certifi's public cacert.pem into the container (`bench/cabundle.py`, shared mixin) and receive `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`/`CURL_CA_BUNDLE` via `--ae`; the Python side runs as `adapter:FreehandCAAgent` (upstream FreehandAgent plus the mixin, otherwise unchanged). All 10 trials counted above (5 tasks x 2 harnesses) were run in one uniform pass with this injection; an earlier pass without it (4 of 5 tasks, same outcomes class: all model failures) was superseded and removed (recoverable from git history) and is not counted.
- Interim swap: `freecad-platform-drawing` was briefly run in place of `bun-sourcemap-leak` without user approval; the swap was reverted and those jobs are not counted.
- Smoke-test trials and the oracle check are separate runs and are not included in any number above.
- The 5-task subset was chosen for low local load (2 CPUs / 4 GB, single container, small images) and shortest expert time estimates, so it is biased toward short tasks. This is a harness-equivalence check, not a leaderboard number; accuracy on 5 tasks has very wide error bars.
- Sanity tasks are custom (not Terminal-Bench): `bench/sanity_tasks/{csv-top3,fix-inventory,shell-spec,config-report}`, single-container Harbor tasks (python:3.12-slim + ca-certificates + pytest, verifier = pytest, no LLM judge). Each reference solution passes the verifier under Harbor's oracle agent (reward 1.0 x4) and the verifier gives 0 on the untouched environment. Run with `bench/run_sanity.sh`, identical agent config to the TB4 runs.
- Terminal-Bench 2.0 section (`bench/tasks_tb2.txt`, `bench/run_tb2.sh`): task images checked for size (42-468 MB) and for TLS to the model endpoint with the injected CA bundle (a 401/403 reply = TLS ok) before running. An earlier plan to run a second TB4 batch (freecad-*, roy-polymorph-cn, vllm-deepseek-streaming) was stopped partway and replaced by this section; those trials (`bench/jobs_tb4b/`, git-ignored) are excluded from every number here.
- TB 2.0 agent cap: a first TB 2.0 pass used the TB4 multiplier 0.125, which cut TB 2.0 agents (task timeouts 600-7200 s) to about 2 minutes. It was discarded (kept in `bench/jobs_tb2_cap112/`, git-ignored) and the section was rerun for both harnesses with a 3600 s agent cap per task (`AGENT_CAP_SEC=3600` in `bench/run_tasks.sh`). Only the rerun is counted.
- Excluded runs that still cost real money (about $2.4 for the discarded 112 s-cap TB 2.0 pass and about $4.4 for the stopped TB4 batch 2 pass, mostly Freehand), so extra real spend beyond the counted total is roughly $7. In the stopped TB4 batch 2 pass, gohand's first trial (`freecad-platform-drawing`) died on a persistent upstream HTTP 500 after the 5-attempt retry budget; Python Freehand's retry loop is the same, so this was provider-side, not a port bug; that pass was abandoned before it could be rerun.
- GLM-5 has no published number in the Freehand paper, so there is no reference score to compare against.
- One trial per task: model sampling variance means the two harnesses can differ in pass/fail even if behaviourally identical; the equivalence evidence is `make parity`, not these outcomes.
- Agent timeout is 0.125x the task timeout (1 h cap) and verifier timeout is 3x; both identical for the two harnesses.
- Cost uses a Bedrock list price taken from third-party trackers, while the model was actually served through an OpenAI-compatible endpoint; the dollar figures are a standardised estimate, not an invoice.

## Full Terminal-Bench 2.0 coverage

Machine-readable: `docs/results/results.json`. 89 dataset tasks: 5 run on both harnesses, 0 skipped with a recorded reason (`bench/tb2_skipped.txt`).

- Real GLM-5 spend (full TB 2.0, $1.00 / $3.20 per 1M tokens, cached billed as input): **$2.21** of budget **$100.00**. The flat status-line meter ($22.56) is shown for reference only and is not used for the budget.
- GoHand harness-caused failures: **0**. Freehand harness-caused failures: **0**.

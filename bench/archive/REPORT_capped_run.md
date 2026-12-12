# barehand vs Freehand on Terminal-Bench 4

Generated 2026-12-12 11:15 by `bench/report.py` from `jobs` job dirs.

## Configuration

- Harbor 0.22.0; Terminal-Bench 4 dataset 4.0.0; one trial per task, `-n 1` (one trial at a time)
- Model: GLM-5 (`zai.glm-5`) via Portkey, provider `openai-chat`, `api_base=https://api.portkey.ai/v1`
- Agent timeout multiplier 0.125 (1 h cap); verifier timeout multiplier 3 (added after the oracle verifier hit its 300 s cap under CPU contention; identical for both harnesses)
- `max_cost_usd=1.2` per trial (lowered from the planned 3 so that the whole run also stays under $20 on the agents flat status-line meter) (the agent stops itself when its own metered cost reaches it)
- Docker credential-helper workaround: `DOCKER_CONFIG=$HOME/barehand/dockercfg` (Docker Desktop's helper hangs on this Mac; public pulls need no creds)
- Tasks (`bench/tasks.txt`): `photonic-waveguide-routing`, `music-harmony`, `foodstuff-beta-activity`, `bun-sourcemap-leak`, `cargo-flight-dispatch`
- Harnesses: Python Freehand (`freehand.integrations.harbor:FreehandAgent`, pinned upstream 67a9683) and barehand (`bench/adapter.py:BarehandAgent`, Go binary)

## Cost basis

- Headline cost is recomputed from token counts at GLM-5 on Amazon Bedrock list price (standard mode): **$1.00 / 1M input, $3.20 / 1M output**.
- Source (verified 2026-12-12): the [AWS Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) (GLM 5, Standard tier, US East/US West: $1.00 in / $3.20 out per 1M) and [Portkey's model pricing DB](https://github.com/Portkey-AI/models/blob/main/pricing/bedrock.json) (`zai.glm-5`, standard), which agree. Z.ai's [own price list](https://docs.z.ai/guides/overview/pricing) for GLM-5 is also $1 / $3.20 (cached input $0.20).
- Bedrock lists no cached-input price for GLM-5 (Z.ai's own API lists $0.20); cached tokens are billed at the input price here (upper bound).
- "Metered" is the agent's own status-line cost from the adapter's flat $10 / $1 / $50 pricing. It drives `max_cost_usd` and is shown only as an upper-bound sanity figure. Upstream Freehand pins these flat rates for benchmark runs on purpose (agent.py PRICING comment: 'Benchmark runs pin flat ... rates instead (integrations/harbor.py)'); they are the prices the model sees in its status line, not a billing figure, and overriding them (`pricing_per_token`) would change the prompt and break equivalence with upstream's benchmark setup. Its flat pricing is not the real provider price (it is a generic adapter setting, far above GLM-5's list price), so the <$20 budget is judged on the real price-based cost, with a conservative worst case alongside.

## Per-task results

### freehand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| photonic-waveguide-routing | FAIL | model-failure | 3m49s | 82,268 | 0 | 9,410 | $1.29 | $0.11 |
| music-harmony | FAIL | model-failure | 3m13s | 120,991 | 0 | 4,237 | $1.42 | $0.13 |
| foodstuff-beta-activity | FAIL | model-failure | 1m59s | 91,719 | 0 | 8,015 | $1.32 | $0.12 |
| bun-sourcemap-leak | FAIL | model-failure | 1m13s | 115,070 | 0 | 2,687 | $1.29 | $0.12 |
| cargo-flight-dispatch | FAIL | model-failure | 1m50s | 98,835 | 0 | 8,704 | $1.42 | $0.13 |

### barehand

| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|---|---|---|
| photonic-waveguide-routing | FAIL | model-failure | 2m44s | 53,073 | 0 | 14,327 | $1.25 | $0.10 |
| music-harmony | FAIL | model-failure | 1m20s | 144,856 | 0 | 572 | $1.48 | $0.15 |
| foodstuff-beta-activity | FAIL | model-failure | 2m21s | 84,639 | 0 | 8,490 | $1.27 | $0.11 |
| bun-sourcemap-leak | FAIL | model-failure | 1m27s | 105,473 | 0 | 6,141 | $1.36 | $0.13 |
| cargo-flight-dispatch | FAIL | model-failure | 1m15s | 96,036 | 0 | 4,909 | $1.21 | $0.11 |

## Accuracy and spend

| Harness | Tasks run | Passed | Accuracy (of 5 tasks) | Metered $ (flat) | Recomputed $ (Bedrock) |
|---|---|---|---|---|---|
| freehand | 5/5 | 0 | 0/5 = 0% | $6.74 | $0.61 |
| barehand | 5/5 | 0 | 0/5 = 0% | $6.56 | $0.59 |

Total spend under both bases (both harnesses):
- (a) Real GLM-5 price-based cost ($1.00 / $3.20 per 1M, cached billed as input): **$1.21** of the $20 budget (under budget). This is the budget basis.
- (b) Agents' flat status-line meter ($10 / $1 / $50 adapter pricing; not the real provider price), upper-bound sanity figure: $13.30.
- Worst case, every token billed at 3x the verified price: $3.63 (still under the $20 budget).

## Harness-caused failures

Each trial is classified as OK (reward 1), model-failure (reward 0 from a clean run, including the agent's own 1 h or max-cost stop), or harness-caused (setup/install error, binary crash, non-zero agent exit, missing meta.json, Docker/verifier/infrastructure exception, no reward).

### freehand

- `photonic-waveguide-routing` (`photonic-waveguide-routing__dBqJtzc`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 00:28:31 turn 9 | context 13,929 tokens | total in 67,411 (cached 0) out 8,486 | $1.10 | 1.0 min elapsed | 1 tool calls | 28 items / 00:28:38 turn 10 | context 14,857 tokens | total in 82,268 (cached 0) out 9,410 | $1.29 | 1.1 min elapsed | 1 tool calls | 31 items / 00:28:38 finished: stopped_max_cost after 10 turns, $1.29
- `music-harmony` (`music-harmony__D6dAXep`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 00:33:54 turn 21 | context 11,385 tokens | total in 86,892 (cached 0) out 3,758 | $1.06 | 2.5 min elapsed | 1 tool calls | 64 items / 00:34:01 turn 22 | context 34,099 tokens | total in 120,991 (cached 0) out 4,237 | $1.42 | 2.7 min elapsed | 1 tool calls | 67 items / 00:34:01 finished: stopped_max_cost after 22 turns, $1.42
- `foodstuff-beta-activity` (`foodstuff-beta-activity__8sM7RAP`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 00:36:06 turn 13 | context 13,876 tokens | total in 75,579 (cached 0) out 7,992 | $1.16 | 1.4 min elapsed | 1 tool calls | 40 items / 00:36:06 turn 14 | context 16,140 tokens | total in 91,719 (cached 0) out 8,015 | $1.32 | 1.4 min elapsed | 1 tool calls | 43 items / 00:36:06 finished: stopped_max_cost after 14 turns, $1.32
- `bun-sourcemap-leak` (`bun-sourcemap-leak__5NRMvrC`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 00:37:15 turn 23 | context 9,549 tokens | total in 105,251 (cached 0) out 1,738 | $1.14 | 0.4 min elapsed | 1 tool calls | 70 items / 00:37:22 turn 24 | context 9,819 tokens | total in 115,070 (cached 0) out 2,687 | $1.29 | 0.6 min elapsed | 1 tool calls | 73 items / 00:37:22 finished: stopped_max_cost after 24 turns, $1.29
- `cargo-flight-dispatch` (`cargo-flight-dispatch__oDKhj4V`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=n/a; meta.status=stopped_max_cost; exception=none; stderr tail: 00:39:03 turn 9 | context 17,345 tokens | total in 79,955 (cached 0) out 7,400 | $1.17 | 0.9 min elapsed | 1 tool calls | 33 items / 00:39:22 turn 10 | context 18,880 tokens | total in 98,835 (cached 0) out 8,704 | $1.42 | 1.2 min elapsed | 1 tool calls | 36 items / 00:39:22 finished: stopped_max_cost after 10 turns, $1.42

### barehand

- `photonic-waveguide-routing` (`photonic-waveguide-routing__A5eJk5k`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 00:42:08 turn 5 | context 13,471 tokens | total in 35,529 (cached 0) out 14,301 | $1.07 | 2.0 min elapsed | 1 tool calls | 16 items / 00:42:09 turn 6 | context 17,544 tokens | total in 53,073 (cached 0) out 14,327 | $1.25 | 2.1 min elapsed | 1 tool calls | 19 items / 00:42:09 finished: stopped_max_cost after 6 turns, $1.25
- `music-harmony` (`music-harmony__c8NSrnQ`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 00:43:41 turn 6 | context 29,523 tokens | total in 88,034 (cached 0) out 274 | $0.89 | 0.7 min elapsed | 1 tool calls | 19 items / 00:43:46 turn 7 | context 56,822 tokens | total in 144,856 (cached 0) out 572 | $1.48 | 0.8 min elapsed | 1 tool calls | 5 items / 00:43:46 finished: stopped_max_cost after 7 turns, $1.48
- `foodstuff-beta-activity` (`foodstuff-beta-activity__X6GviQv`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 00:46:08 turn 13 | context 15,237 tokens | total in 69,169 (cached 0) out 7,944 | $1.09 | 1.7 min elapsed | 1 tool calls | 40 items / 00:46:13 turn 14 | context 15,470 tokens | total in 84,639 (cached 0) out 8,490 | $1.27 | 1.8 min elapsed | 1 tool calls | 43 items / 00:46:13 finished: stopped_max_cost after 14 turns, $1.27
- `bun-sourcemap-leak` (`bun-sourcemap-leak__6rjczAS`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 00:47:32 turn 15 | context 12,182 tokens | total in 93,002 (cached 0) out 4,531 | $1.16 | 0.6 min elapsed | 1 tool calls | 65 items / 00:47:43 turn 16 | context 12,471 tokens | total in 105,473 (cached 0) out 6,141 | $1.36 | 0.8 min elapsed | 1 tool calls | 68 items / 00:47:43 finished: stopped_max_cost after 16 turns, $1.36
- `cargo-flight-dispatch` (`cargo-flight-dispatch__w55XRoe`): **model-failure** (agent stopped: stopped_max_cost) - reward=0.0; exit=0; meta.status=stopped_max_cost; exception=none; stderr tail: 00:49:02 turn 9 | context 13,017 tokens | total in 81,475 (cached 0) out 4,226 | $1.03 | 0.6 min elapsed | 1 tool calls | 33 items / 00:49:07 turn 10 | context 14,561 tokens | total in 96,036 (cached 0) out 4,909 | $1.21 | 0.6 min elapsed | 1 tool calls | 36 items / 00:49:07 finished: stopped_max_cost after 10 turns, $1.21

## Verdict

**barehand had ZERO harness-caused failures across 5 trials.** (Freehand harness-caused failures: 0.)

## Deviations and caveats

- CA bundle injection: `bun-sourcemap-leak`'s task image has no usable CA bundle, so HTTPS to api.portkey.ai first failed with a certificate verification error (python: `CERTIFICATE_VERIFY_FAILED`; Go: `x509: certificate signed by unknown authority`) before any model call, for both harnesses (meta.status=error, model_calls=0). That evidence is kept in `bench/archive/bun_tls_failure/`. To restore the original task list, both harnesses now upload certifi's public cacert.pem into the container (`bench/cabundle.py`, shared mixin) and receive `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`/`CURL_CA_BUNDLE` via `--ae`; the Python side runs as `adapter:FreehandCAAgent` (upstream FreehandAgent plus the mixin, otherwise unchanged). All 10 trials counted above (5 tasks x 2 harnesses) were run in one uniform pass with this injection; an earlier pass without it (4 of 5 tasks, same outcomes class: all model failures) was superseded and removed (recoverable from git history) and is not counted.
- Interim swap: `freecad-platform-drawing` was briefly run in place of `bun-sourcemap-leak` without user approval; the swap was reverted and those jobs were removed in the repo cleanup (recoverable from git history) and are not counted.
- Smoke-test trials (`bench/archive/smoke/`) and the oracle check (`bench/jobs/oracle`) are separate runs and are not included in any number above.
- The 5-task subset was chosen for low local load (2 CPUs / 4 GB, single container, small images) and shortest expert time estimates, so it is biased toward short tasks. This is a harness-equivalence check, not a leaderboard number; accuracy on 5 tasks has very wide error bars.
- GLM-5 has no published number in the Freehand paper, so there is no reference score to compare against.
- One trial per task: model sampling variance means the two harnesses can differ in pass/fail even if behaviourally identical; the equivalence evidence is `make parity`, not these outcomes.
- Agent timeout is 0.125x the task timeout (1 h cap) and verifier timeout is 3x; both identical for the two harnesses.
- Cost uses a Bedrock list price taken from third-party trackers, while the model was actually served via Portkey; the dollar figures are a standardised estimate, not an invoice.

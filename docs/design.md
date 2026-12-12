# gohand — a 1:1 Go port of Microsoft Freehand

Decided 2026-12-12 with Sarthak. This file is the source of truth for the `/goal` run.

## Layout

```
workspace/
├── freehand/   upstream github.com/microsoft/FreeHand pinned at 67a9683 (2026-12-11). READ-ONLY reference.
└── gohand/   this repo: the Go port, its verifier and the benchmark harness
    ├── cmd/gohand/        main binary (replaces `python3 src/agent.py`)
    ├── internal/            loop, bashtool, providers/{responses,chat,anthropic}, compaction,
    │                        jsonx (ordered JSON), meta/pricing, auth (ChatGPT OAuth, Google), ws (steering)
    ├── parity/              the verifier (see below)
    ├── bench/               Harbor adapter, task subset list, results/, REPORT.md
    └── Makefile             make parity | make bench-oracle | make bench-smoke | make bench | make report
```

## Decisions

| Item | Decision |
|---|---|
| Name | gohand |
| Scope | Everything in `freehand/src/freehand/runtime/` 1:1: agent.py, providers.py (Responses incl. SSE + WebSocket steering, Chat Completions incl. vendor quirk tables, Anthropic incl. Vertex/Bedrock/Foundry presets), compaction.py, progress.py, calltrace.py, shellenv.py, auth.py (ChatGPT OAuth PKCE + refresh + Google ADC), wsclient.py, run.sh. Out of scope: copilot.py/copilot_bridge (needs native runtime; not runtime-path), TUI, web, desktop, ACP, MCP. |
| Benchmark | Terminal-Bench 4 (`terminal-bench/terminal-bench@4.0.0`), via Harbor pinned to **0.22.0** (paper's version). |
| Model (revised 2026-12-12) | **GLM-5 on AWS Bedrock via Portkey** (the only LLM available to the author; the Portkey key's default config forces `zai.glm-5`). Freehand provider `openai-chat`, `api_base=https://api.portkey.ai/v1`, `api_key_env=PORTKEY_API_KEY`, `model=zai.glm-5`. Portkey accepts the key as `Authorization: Bearer` (verified), so no custom headers are needed. The paper has **no GLM-5 number**, so accuracy is compared Python-Freehand vs gohand only. |
| Subset (revised) | **5 tasks** in `bench/tasks.txt` (2 CPU / 4 GB / single container / short). Same 5 for both harnesses → 10 trials total. |
| Subset swap (REVERTED 2026-12-12) | `bun-sourcemap-leak` was briefly swapped for `freecad-platform-drawing` because its image lacks a CA bundle (TLS to api.portkey.ai failed for both harnesses, 0 model calls). The swap lacked user approval and is reverted: the original 5 tasks are restored and a CA bundle (certifi cacert.pem, uploaded by `bench/cabundle.py`, `SSL_CERT_FILE` via `--ae`) is injected identically for both harnesses. Failure evidence in `bench/excluded_jobs/`; freecad interim jobs in `bench/extra_jobs/`. |
| Load | `--n-concurrent 1` (one trial at a time), `--agent-timeout-multiplier 0.125` (8 h → 1 h cap per task, identical for both harnesses), `--delete` to remove images/volumes after each trial. |
| Budget | GLM-5 on Bedrock is cheap; cap each task with `--ak max_cost_usd=15` (flat-meter units, ~$1.50 real per task; revised after capped runs at 3 and 1.2 stopped agents too early; budget judged on real GLM-5 spend) and abort if the whole run passes $20 (by Freehand's own meter). |

## Ground rules

- Python Freehand is the oracle. When behaviour is ambiguous, the Python output wins; never "improve" behaviour in the port.
- API key only via env var (`PORTKEY_API_KEY`, from an env file outside the repo); never written into this repo, logs or commits.
- Freehand's published numbers have no per-task data and no task list, so the subset accuracy is compared against **Python Freehand on the same 5 tasks**. The paper has no GLM-5 result, so there is no paper number to compare to.

## Verifier (`make parity`, $0, offline)

1. **Function parity (golden vectors).** `parity/gen_golden.py` imports the pinned Python runtime and records inputs→outputs for every pure function (truncate_middle, estimate/context_tokens/fingerprint, pricing/base_model/cost+round, retry_delay formula, error classification/failure_text/error_detail/overflow/rejects_transcript_edit, filter_env/fnmatch, utf-8 replace decoding, JSON encoders in all their separator/ensure_ascii modes, image sniffing/dims, provider wire conversion to/from Responses/Chat/Anthropic, chat effort tables, PKCE/ID-token checks). Go tests must reproduce every vector exactly.
2. **End-to-end differential.** Every scripted session in Freehand's tests (tests/fakes.py FakeResponses + the Anthropic/Chat fakes in test_providers.py, test_compaction.py) runs through both the Python runtime and the Go binary in fresh session dirs. Compared byte-for-byte after normalising only UUIDs, timestamps, durations and paths: each HTTP request (path, headers minus User-Agent, body), transcript.json, .state/meta.json (minus t0/elapsed/src_hash/version), log/outputs/*, log/result.md, journal event sequence, exit code.
3. **Freehand's own test suite against Go.** test_runtime.py, test_compaction.py, test_providers.py (runtime-scoped parts) run with a fixture that launches the Go binary instead of `load_runtime(h).Agent(h).run()`.
4. **Allowlist.** `parity/ALLOWLIST.md`: every tolerated difference with a one-line justification (e.g. src_hash, Python traceback text, `[Errno …]` OS error wording). Anything not listed = failure.

## Benchmark steps

1. `make bench-oracle`: Harbor `-a oracle` on 1 task → proves Docker + dataset work ($0).
2. `make bench-smoke`: 1 task with Python Freehand (`freehand.integrations.harbor:FreehandAgent`) and 1 with gohand (`bench/adapter.py:GoHandAgent`, uploads static linux/amd64 binary, chmod +x, no python bootstrap) → confirms key passing, meta.json polling, log download.
3. `make bench`: the 5 tasks in bench/tasks.txt × both harnesses, `-n 1`, 1 h agent cap, `--delete`.
4. `make report` → `docs/results/REPORT.md`: per-task pass/fail for both, accuracy both, cost recomputed from tokens at GLM-5 Bedrock list price (the adapter's flat $10/$1/$50 status-line pricing is NOT used), tokens, time, and every harness-caused failure (setup error, crash, non-zero exit not caused by the model).

## Known traps (from the inventory, 2026-12-12)

- Ordered JSON with int/float preservation and Python float repr; custom encoder for `indent=1`, `", "`/`": "` and compact modes; Go escapes U+2028/9 by default.
- Code-point (rune) string semantics for all truncations; Python `errors="replace"` decoding differs from `strings.ToValidUTF8`.
- RE2: rewrite lookahead at agent.py:566; `$` and `\s`/`\b` differences.
- bash tool: `Setsid`, kill with `syscall.Kill(-pid, SIGKILL)` (not CommandContext), pass `*os.File` as stdout/stderr (avoid pipe-wait on `nohup … &`), negative exit code from WaitStatus.
- Retry ladder order mirrors Python's except-clause order; uncapped `0.2*2**n` backoff.
- Cost: guard against FMA (`float64(a*b)`), round via FormatFloat/ParseFloat.
- Anthropic SDK: `CacheControl` must use `anthropic.NewBetaCacheControlEphemeralParam()` (zero value is omitted — verified).
- Harbor adapter chmods only `*.sh`/`agent.py`; trace dir resolves to `/.freehand.trace` for root `/freehand`.
- Key passing is verified: `--ae PORTKEY_API_KEY=…` (see Verified facts).

## Verified facts from setup (2026-12-12)

- Harbor 0.22.0 installed in `bench/.venv` (Python 3.12 via uv). TB4 4.0.0 downloaded to `bench/datasets/terminal-bench/` (66 tasks).
- 66 tasks: 3 need a GPU (fp8-rmsnorm-gemm, jax-speedrun-gpu, math-eval-grader) → 63 CPU tasks, matching the paper's 63.
- Every task uses a prebuilt image (`harborframework/terminal-bench:*` pinned by sha256), `environment_mode = "separate"` (the verifier runs in its own container after the agent container stops; agent work is passed via `[[verifier.collect]]` artifacts), agent timeout 28800 s. 11 tasks are multi-container (docker-compose with sidecars).
- This Mac's Docker: 12 CPUs, ~11.9 GB RAM, ~100 GB free disk. Tasks need 2–16 CPUs and 4–32 GB. **Only 53 tasks fit (≤4 CPUs, ≤8 GB, no GPU); the 5 chosen tasks need only 2 CPU / 4 GB, ~0.9 GB of images.** Run with `-n 1`.
- API key: pass with `--ae PORTKEY_API_KEY=$PORTKEY_API_KEY`. Harbor 0.22.0 applies agent `extra_env` to every exec during agent setup/run (trial.py:504, 1453) and scrubs those values out of the jobs dir (trial.py `_scrub_jobs_dir`).
- Needs a **Console API key (`sk-ant-api03-…`)**. A `claude setup-token` OAuth token (`sk-ant-oat01-…`) is for Claude Code itself, and Freehand sends it as `x-api-key`, which OAuth tokens don't use; don't use one here.

## Prerequisites (Sarthak)

- Docker Desktop running (daemon was off on 2026-12-12; Intel x86_64 Mac → linux/amd64 images native).
- `brew install go` (latest stable was go1.27.5).
- Credentials: Portkey key in an env file outside the repo. Go and Docker installed.
- Python 3.12 for Harbor comes from `uv` (already installed).

## LLM credentials

Export `PORTKEY_API_KEY` from an env file kept outside the repo (mode 0600; `bench/run_tasks.sh` sources `$GOHAND_ENV_FILE`). Pass it to Harbor with `--ae PORTKEY_API_KEY=$PORTKEY_API_KEY`. Never print it.

Harbor command shape (both harnesses identical except `-a`):
```
.venv/bin/harbor run -p datasets/terminal-bench/<task> -a <agent import path> -m zai.glm-5 \
  --ak provider=openai-chat --ak api_base=https://api.portkey.ai/v1 --ak api_key_env=PORTKEY_API_KEY \
  --ak max_cost_usd=15 --ae PORTKEY_API_KEY=$PORTKEY_API_KEY \
  -n 1 --agent-timeout-multiplier 0.125 --delete -o jobs/<harness>
```
Smoke-test early: Freehand's `_chat_effort` table may send GLM `thinking` fields that Bedrock-through-Portkey rejects; if so, fix via `--ak request_extra=…` / `reasoning_effort` identically for both harnesses and record it in REPORT.md.

## Goal condition (for `/goal`)

> Done when: (1) `make parity` in the repo root exits 0 — all golden vectors, all differential sessions and the retargeted Freehand runtime tests pass, with every tolerated difference justified in parity/ALLOWLIST.md; and (2) docs/results/REPORT.md exists showing Python Freehand and gohand each ran the same 5 Terminal-Bench 4 tasks listed in bench/tasks.txt with GLM-5 via Portkey through Harbor 0.22.0 (one trial at a time), with zero harness-caused failures for gohand, per-task results and accuracy for both, and total spend under $20.

## Decisions: extra evidence runs (added after the 0/5 TB4 result)
- Custom sanity tasks (`bench/sanity_tasks/`, 4 achievable single-container tasks, pytest verifiers, oracle-validated) and a Terminal-Bench 2.0 subset (`bench/tasks_tb2.txt`: the 4 easy tasks + 1 medium, chosen for single container / small image / no external services) are run on both harnesses with the identical config (`bench/run_tasks.sh`, via `bench/run_sanity.sh` / `bench/run_tb2.sh`). Z.ai's published GLM-5 TB 2.0 score (56.2%, Terminus-2 harness) is context only, not a comparison target.
- A first plan (second TB4 batch) was stopped midway and replaced by the TB 2.0 section; its jobs live in `bench/jobs_tb4b/` (git-ignored) and are not reported.
- `bench/report.py` has one section per set; verdict/harness-failure logic is unchanged and spans all sections.

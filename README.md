# GoHand — a Go port of Microsoft Freehand's agent runtime

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Go version](https://img.shields.io/badge/go-1.27-00ADD8.svg?logo=go&logoColor=white)](go.mod)
[![CI](https://github.com/SARTHAK2511/GoHand/actions/workflows/ci.yml/badge.svg)](https://github.com/SARTHAK2511/GoHand/actions/workflows/ci.yml)

**GoHand is a parity-tested Go implementation of the Freehand AI coding agent runtime: a single static binary for running
a terminal LLM agent harness, benchmarked on Terminal-Bench with Harbor and checked against the Python original.**

GoHand (formerly *barehand*) reimplements Freehand's agent runtime (`src/freehand/runtime/`: the loop, providers,
compaction, the `bash` tool, state files and the `run.sh` contract) and verifies it against the Python original
instead of trusting it. It is pinned to upstream commit `67a9683`. Useful if you run agent evals, build agent
environments, or want an LLM agent harness without a Python runtime.

> **Not affiliated with, sponsored by or endorsed by Microsoft.** "Freehand" and "Microsoft" belong to their owners.
> This is an independent derived work under the MIT license; see [LICENSE](LICENSE) and
> [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Claim: a faithful, parity-verified port of the **headless
> runtime path**. It is **not** a complete 1:1 port of Freehand (see [Scope and known differences](#scope-and-known-differences)).

## What is GoHand and why Go

- One static binary: about 8 MB for linux/amd64 (12 MB on macOS), no Python interpreter or virtualenv to install.
- Measured on the same scripted sessions ([docs/results/MEMORY.md](docs/results/MEMORY.md), macOS, 7 runs each):
  peak RSS of the agent process 8 MiB vs 37 MiB (idle turn), 13 vs 46 MiB (30 bash turns), 14 vs 50 MiB (200-turn
  compaction stress); about 91 ms vs 322 ms from spawn to the first model request. With multi-MB payloads the gap
  narrows to roughly 1.5x. Host-only numbers, not container numbers.

## Install and quick start

```bash
go build -o bin/gohand ./cmd/gohand        # or: make build (also builds the static linux/amd64 binary)
```

## Usage

GoHand takes the same configuration as the Python runtime (it replaces `python3 src/agent.py`): it is configured by
`FREEHAND_SESSION` (the session directory, containing `config.json`, `prompt.md`, `task.md`), `FREEHAND_HOME`, and
the provider key in the environment variable named by `api_key_env`. Run it the way Freehand's `run.sh` does:

```bash
export PORTKEY_API_KEY=...                  # whatever api_key_env names in config.json
export FREEHAND_SESSION=/path/to/session
cd "$FREEHAND_SESSION" && mkdir -p log .state && exec /path/to/bin/gohand 2>> log/stderr.log
```

Providers: Responses (SSE), Chat Completions (with vendor quirk tables), Anthropic (+ Vertex / Bedrock / Foundry
presets), ChatGPT OAuth and Google ADC. See [Freehand's docs](https://github.com/microsoft/FreeHand/tree/67a9683/docs)
for the session and config format; GoHand does not redefine it. Never put keys in files or commits.

## Scope and known differences

Out of scope: the Copilot provider (returns an error), TUI, web UI, desktop app, ACP, MCP. Interactive loop pieces
(observer, hooks, inbox, `switch_api`, `tools_gate`, WebSocket steering for Responses) are ported at package level but
not reachable from the headless entry point. Known differences (Python raises on ints over 4300 digits and on lone
surrogates, TLS error text, proxy/localhost exemption details, approximated invalid-JSON error text for Anthropic
partial tool JSON) and the limits of the verification (offline fakes; only `openai-chat` ran against a real endpoint)
are in [docs/scope.md](docs/scope.md) and [parity/ALLOWLIST.md](parity/ALLOWLIST.md).

## How parity is verified (parity testing against Python Freehand)

`make parity` (offline, no API calls, exit 0 only if every layer passes; see [docs/parity.md](docs/parity.md)):

1. **Golden vectors**: the real Python functions run on generated inputs; Go reproduces the outputs (343 Go tests).
2. **Differential sessions**: 283 scripted fake-server sessions run through Python and through GoHand; every
   artifact (requests, transcript, state files, logs, exit code) is compared after normalisation.
3. **Freehand's own runtime tests** retargeted at the Go binary (68 pass, 47 skipped because they reach into the
   Python process).

Every tolerated difference is a row in [parity/ALLOWLIST.md](parity/ALLOWLIST.md) with a justification; anything else
fails. Requires the pinned upstream checkout next to this repo (`../freehand` at `67a9683`, never modified).

## Benchmarks and agent evals: results on Terminal-Bench (honest framing)

Harbor 0.22.0, one trial per task, model GLM-5 (`zai.glm-5`) via Portkey on the `openai-chat` provider, identical
settings for both harnesses. Full per-task tables, costs and caveats: [docs/results/REPORT.md](docs/results/REPORT.md).

| Section | Python Freehand | GoHand |
|---|---|---|
| 5 hard Terminal-Bench 4 tasks | 0/5 | 0/5 |
| 4 custom sanity tasks | 4/4 | 4/4 |
| 5 Terminal-Bench 2.0 tasks | 2/5 | 3/5 |

- The two harnesses are **equal** on the original 5 TB4 tasks: the tasks are hard and the failures are the model giving
  up or hitting its cost/time stop, not harness faults.
- On the TB 2.0 subset the 3/5 vs 2/5 difference is a **single trial** and is within run-to-run model variance. It is
  **not** a claim that GoHand is better. The evidence of equivalence is `make parity`, not these outcomes.
- GoHand had zero harness-caused failures in 14 trials. Real GLM-5 spend for the counted runs was about $10.7 (Bedrock
  list price; roughly $7 more went to discarded runs). Five-task subsets have very wide error bars and are biased toward
  short tasks.

Reproduce: `make bench-oracle`, `make bench-smoke`, `make bench`, `make report`; see [docs/benchmarks.md](docs/benchmarks.md).

## Comparison with Python Freehand

| | Python Freehand | GoHand |
|---|---|---|
| Runtime | Python 3.10+ and dependencies | one static Go binary, standard library only |
| Surface | CLI, TUI, web, desktop, ACP, MCP | headless runtime path only |
| Idle memory / startup (measured, macOS) | 37 MiB / 322 ms | 8 MiB / 91 ms |
| Behaviour | the oracle | verified against it (see parity above) |

Use Freehand itself for the interactive tools; use GoHand when you need the headless agent loop as a small binary,
for example inside evaluation containers.

## FAQ

**What is GoHand?** An unofficial Go port of the headless runtime of Microsoft Freehand, an LLM coding agent harness
that gives a model one `bash` tool and control of its own context.

**Is GoHand official or endorsed by Microsoft?** No. It is an independent community project under the MIT license.

**Is it a complete port of Freehand?** No. It covers the headless runtime path; the TUI, web, desktop, ACP, MCP and the
Copilot provider are out of scope ([scope](docs/scope.md)).

**How do you know the Go port behaves like the Python original?** Golden vectors, 283 differential sessions and
Freehand's own runtime tests, with every tolerated difference listed in [parity/ALLOWLIST.md](parity/ALLOWLIST.md).

**Is GoHand better at Terminal-Bench than Freehand?** No such claim is made: results are equal within noise
(see benchmarks above).

**Which models and providers work?** Responses, Chat Completions, Anthropic (plus Vertex, Bedrock, Foundry presets),
ChatGPT OAuth and Google ADC are ported; only Chat Completions (GLM-5 via Portkey) was run live.

**How do I run Terminal-Bench with GoHand?** Use the Harbor adapter in `bench/` ([docs/benchmarks.md](docs/benchmarks.md)).

## Repository layout

```
cmd/gohand/     binary entry point
internal/       loop, providers/{responses,chat,anthropic,common}, bashtool, shellenv, compaction, progress,
                calltrace, auth, wsclient, jsonx (ordered JSON, Python-compatible encoders), pyx, textutil
parity/         verifier: golden vectors, differential runner, runtime tests, ALLOWLIST.md
bench/          Harbor adapter, run scripts, sanity tasks, report generator, memory measurement
docs/           index.md; design, scope, parity, benchmarks, results
```

## Contributing, security, support

[CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [SECURITY.md](SECURITY.md) ·
[SUPPORT.md](SUPPORT.md) · [CHANGELOG.md](CHANGELOG.md) · [AGENTS.md](AGENTS.md)

Like Freehand, GoHand has no sandbox: the model's commands run with your permissions. Run it in a container for
untrusted work.

## About the author

Sarthak Bhatore ([GitHub: SARTHAK2511](https://github.com/SARTHAK2511)) works at ProcureYard and is currently
deep-diving into LLM evals and agent environments; this project grew out of that work: building and verifying
evaluation harnesses and environments for agents.
LinkedIn: [sarthak-bhatore](https://www.linkedin.com/in/sarthak-bhatore-004aaa1ba/)

## License

MIT. Copyright Microsoft Corporation (original Freehand) and GoHand contributors.

# GoHand

<p align="center">
  <a href="https://github.com/SARTHAK2511/GoHand/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/SARTHAK2511/GoHand/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&labelColor=0B0B0C&label=CI"></a>
  <a href="https://github.com/SARTHAK2511/GoHand/releases"><img alt="Release" src="https://img.shields.io/github/v/release/SARTHAK2511/GoHand?style=for-the-badge&logo=github&logoColor=white&labelColor=0B0B0C&color=0E9FD8"></a>
  <a href="go.mod"><img alt="Go 1.27" src="https://img.shields.io/badge/go-1.27-00ADD8?style=for-the-badge&logo=go&logoColor=white&labelColor=0B0B0C"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-3A78FF?style=for-the-badge&labelColor=0B0B0C"></a>
</p>

**A parity-tested Go port of Microsoft Freehand's agent runtime.**

GoHand is an AI coding agent runtime and terminal LLM agent harness in one static Go binary. It reimplements Freehand's
headless runtime (`src/freehand/runtime/`: the loop, providers, compaction, the `bash` tool, state files and the
`run.sh` contract) and checks it against the Python original instead of trusting it. It is built for running
Terminal-Bench tasks with Harbor and for agent evals and environments, without a Python runtime in the container.
Pinned to upstream commit `67a9683`.

[Quick start](#quick-start) · [Status](docs/status.md) · [Parity](docs/parity.md) · [Benchmarks](docs/benchmarks.md) ·
[Results](docs/results/REPORT.md) · [Design](docs/design.md) · [Changelog](CHANGELOG.md)

> [!NOTE]
> **GoHand is an unofficial community project. It is not affiliated with, sponsored by or endorsed by Microsoft.**
> "Freehand" and "Microsoft" belong to their owners. This is an independent derived work under the MIT license; see
> [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
>
> **What is ported:** Freehand's runtime (`freehand/runtime/`), including the interactive pieces of the agent
> (observer, hooks, inbox, `switch_api`, tools gate), WebSocket steering and the Copilot provider ([Status](#status)).
> The differential parity run passes on both macOS and Linux (375/375 sessions on each; the one Linux-specific normalisation is
> `x-stainless-runtime-version`, [A-012](parity/ALLOWLIST.md)).

> Alpha. **GoHand has no sandbox**, like Freehand: the model's commands run with your permissions and nothing asks
> first. Use a container or VM for code you do not trust.

## Table of Contents

- [Quick start](#quick-start)
- [Why Go](#why-go)
- [How parity is verified](#how-parity-is-verified)
- [Results](#results)
- [Status](#status)
- [Comparison with Python Freehand](#comparison-with-python-freehand)
- [FAQ](#faq)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [About the author](#about-the-author)
- [License](#license)

## Quick start

Build the binary (Go 1.27):

```bash
go build -o bin/gohand ./cmd/gohand     # or: make build (also builds the static linux/amd64 binary)
```

GoHand replaces `python3 src/agent.py` and takes the same configuration: `FREEHAND_SESSION` (the session directory,
with `config.json`, `prompt.md` and `task.md`), `FREEHAND_HOME`, and the provider key in the environment variable that
`api_key_env` names. Run it the way Freehand's `run.sh` does:

```bash
export MY_API_KEY=...                   # whatever api_key_env names in config.json
export FREEHAND_SESSION=/path/to/session
cd "$FREEHAND_SESSION" && mkdir -p log .state && exec /path/to/bin/gohand 2>> log/stderr.log
```

Providers: Responses (SSE), Chat Completions (with vendor quirk tables), Anthropic (with Vertex, Bedrock and Foundry
presets), ChatGPT OAuth and Google ADC. The session and config format is Freehand's, not redefined here; see
[Freehand's docs](https://github.com/microsoft/FreeHand/tree/67a9683/docs). Never put API keys in files or commits.

## Why Go

- **One static binary.** About 8 MB for linux/amd64 (12 MB on macOS). No interpreter, no virtualenv.
- **Small and quick to start.** On the same scripted sessions (host macOS, 7 runs each, see
  [docs/results/MEMORY.md](docs/results/MEMORY.md)), peak RSS of the agent process is 8 vs 37 MiB for an idle turn, 13
  vs 46 MiB over 30 bash turns and 14 vs 50 MiB in a 200-turn compaction stress. Spawn to first model request is about
  91 vs 322 ms. With multi-MB payloads the gap narrows to roughly 1.5x. These are host numbers, not container numbers.

## How parity is verified

`make parity` runs offline with no API calls and exits 0 only if every layer passes ([docs/parity.md](docs/parity.md)):

1. **Golden vectors.** The real Python functions run on generated inputs and Go reproduces the outputs (542 Go tests).
2. **Differential sessions.** 375 scripted fake-server sessions run through Python and through GoHand; every artifact
   (requests, transcript, state files, logs, exit code) is compared after normalisation.
3. **Freehand's own runtime tests**, retargeted at the Go binary (68 pass, 47 skipped because they reach into the
   Python process).

Every tolerated difference is a row in [parity/ALLOWLIST.md](parity/ALLOWLIST.md) with a justification; anything else
fails. The verifier needs the pinned upstream checkout next to this repo (`../freehand` at `67a9683`, never modified).

## Results

I didn't have the budget to run the full evals and cover the LLM cost, so I tested GoHand on a small set of tasks with
GLM-5 and these are the results. I'll add more later. Setup: Harbor 0.22.0, one run per task, GLM-5 (`zai.glm-5`)
through a simple OpenAI-compatible chat connection (Freehand's `openai-chat` provider), identical settings for both
harnesses. Per-task tables, costs and caveats are in [docs/results/REPORT.md](docs/results/REPORT.md).

| Section | Python Freehand | GoHand |
|---|---|---|
| 5 original Terminal-Bench 4 tasks | 0/5 | 0/5 |
| 4 custom sanity tasks | 4/4 | 4/4 |
| 5 Terminal-Bench 2.0 tasks | 2/5 | 3/5 |

The two harnesses are equal on the original TB4 tasks: the tasks are hard, and the failures are the model giving up or
hitting its cost or time stop, not harness faults. On the TB 2.0 subset, 3/5 vs 2/5 is a single-run difference within
run-to-run model variance, so I don't read it as GoHand being better. GoHand had zero harness-caused failures in 14
trials. Real GLM-5 spend for the counted runs was about $10.7 (Bedrock list price; roughly $7 more went to discarded
runs).

These numbers come from a small sample. Read them as a sanity check that the port works end to end, not a leaderboard
score; the evidence that GoHand matches Freehand is `make parity`.

To reproduce: `make bench-oracle`, `make bench-smoke`, `make bench`, `make report`. See
[docs/benchmarks.md](docs/benchmarks.md).

## Status

I ported Freehand's runtime: the agent loop with its interactive entry points (observer, hooks, inbox, `switch_api`,
tools gate), the openai-chat, Responses (HTTP and WebSocket steering), Anthropic and Copilot providers, auth, the bash
tool, compaction and call tracing, pinned at upstream `67a9683`. I checked it against the Python original with golden vectors and 375 scripted differential sessions (macOS and Linux).

Freehand's TUI, web, desktop, ACP and MCP interfaces sit on top of that runtime and I have not ported them; I use them
from Freehand itself. `gohand` has `login`, `logout`, `status`, `models`, `trace`, `copilot` and `drive` subcommands for
the parts of Freehand's command line that serve the runtime.

- [x] Agent loop, state files, `run.sh` contract
- [x] openai-chat, Responses and Anthropic providers (Vertex, Bedrock, Foundry presets)
- [x] Auth (ChatGPT OAuth, Google ADC), bash tool, compaction, call tracing
- [x] Copilot provider
- [x] Observer, hooks, inbox, `switch_api`, tools gate, Responses WebSocket steering
- [ ] Full Terminal-Bench 2.0 results (next)

Behavioural notes and what has been run live are in [docs/status.md](docs/status.md) and
[parity/ALLOWLIST.md](parity/ALLOWLIST.md).

## Comparison with Python Freehand

| | Python Freehand | GoHand |
|---|---|---|
| Runtime | Python 3.10+ and dependencies | one static Go binary, standard library only |
| Surface | CLI, TUI, web, desktop, ACP, MCP | the runtime and its command line; no TUI, web, desktop, ACP or MCP |
| Idle memory / startup (host macOS) | 37.1 MiB / 322 ms | 8.0 MiB / 91 ms |
| Behaviour | the oracle | verified against it ([parity](#how-parity-is-verified)) |

Use Freehand itself for the interactive tools. Use GoHand when you need the headless agent loop as a small binary, for
example inside evaluation containers.

## FAQ

**What is GoHand?** An unofficial Go port of the headless runtime of Microsoft Freehand, an LLM coding agent harness
that gives a model one `bash` tool and control of its own context.

**Is there a Go version of Microsoft Freehand?** This one, which ports the runtime. It is community-made
and not endorsed by Microsoft.

**Is GoHand a complete port of Freehand?** It ports the runtime (`freehand/runtime/`), including the Copilot provider,
the interactive loop pieces and WebSocket steering. The TUI, web, desktop, ACP and MCP interfaces are not ported
([Status](#status)).

**How do you know a Go port behaves like the Python original?** Golden vectors, 375 differential sessions and
Freehand's own runtime tests, with every tolerated difference listed in [parity/ALLOWLIST.md](parity/ALLOWLIST.md).
The differential sessions pass on macOS and on Linux (a GitHub Actions run on ubuntu).

**How do I run Terminal-Bench with Harbor and GoHand?** Use the Harbor adapter in `bench/`; see
[docs/benchmarks.md](docs/benchmarks.md).

**Is GoHand better at Terminal-Bench than Freehand?** No such claim is made. Results are equal within noise
([Results](#results)).

**Which models and providers work?** Responses, Chat Completions, Anthropic (with Vertex, Bedrock and Foundry
presets), ChatGPT OAuth and Google ADC are ported. Only Chat Completions (GLM-5 over an OpenAI-compatible endpoint) ran live.

## Repository layout

```
cmd/gohand/     binary entry point
internal/       loop, providers/{responses,chat,anthropic,common}, bashtool, shellenv, compaction, progress,
                calltrace, auth, wsclient, jsonx (ordered JSON, Python-compatible encoders), pyx, textutil
parity/         verifier: golden vectors, differential runner, runtime tests, ALLOWLIST.md
bench/          Harbor adapter, run scripts, sanity tasks, report generator, memory measurement
docs/           index.md; design, status, parity, benchmarks, results
```

## Documentation

- [docs/index.md](docs/index.md) - Documentation index
- [docs/status.md](docs/status.md) - What is ported, what has been run, behavioural notes
- [docs/parity.md](docs/parity.md) - How the verifier works
- [docs/design.md](docs/design.md) - Design decisions
- [docs/benchmarks.md](docs/benchmarks.md) - Running the benchmarks with Harbor
- [docs/results/REPORT.md](docs/results/REPORT.md) - Benchmark report
- [docs/results/MEMORY.md](docs/results/MEMORY.md) - Memory and startup measurements

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md),
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) and [SUPPORT.md](SUPPORT.md).

## About the author

Sarthak Bhatore ([@SARTHAK2511](https://github.com/SARTHAK2511)) works at ProcureYard and is currently deep-diving into
LLM evals and agent environments. This project grew out of that work. Find him on
[LinkedIn](https://www.linkedin.com/in/sarthak-bhatore-004aaa1ba/).

## License

MIT. Copyright Microsoft Corporation (original Freehand) and GoHand contributors. See [LICENSE](LICENSE).

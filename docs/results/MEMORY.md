# Memory footprint and startup: Python Freehand vs gohand (Go)

Measured with `bench/memory/measure.py` (stdlib Python; run as `parity/.venv/bin/python bench/memory/measure.py`).
Raw per-run numbers: `bench/memory/results.json`. Host only (macOS); no container run.

## Method
- Same scripted session through both implementations, using Freehand's local fake Responses server (the one the
  differential runner uses). No API keys, no real model calls.
- Python side: `bash <session>/src/run.sh` (pinned upstream runtime, `python3` = `parity/.venv`). Go side: `bin/gohand`
  started through the same shell wrapper the diff runner uses. Both `exec` into the agent, so the Popen child is the agent.
- Fresh session dir and fresh server per run. Sequential runs, 7 per scenario and side; min / median / max reported.
- **Agent process peak RSS** = `ru_maxrss` from `os.wait4()` on the child (bytes on macOS, KiB on Linux, normalised to MiB).
  This is the headline. It does not include the bash tool's children as separate processes.
- **Process tree peak** = peak of the summed RSS of the agent and all descendants, sampled with `ps` every ~20 ms
  (psutil is not in the venv). `ps` sampling can miss short-lived peaks: for runs under ~0.2 s it undercounts (e.g. the
  Go hello run sampled mostly the wrapper), so the table shows max(sampled tree, wait4 agent peak) per run. Treat the
  tree column as a lower bound; its difference to the agent column (about 2 MiB) is the `bash` tool shells.
- Startup: wall time from process spawn to the fake server receiving the first model request, hello session, 15 runs
  after one discarded warm-up (page cache warm, so "cold" means a fresh process and session dir, not a cold disk).

## Environment
- macOS 15.7.3 (Darwin 24.6.0), Intel Core i7-9750H, 16 GiB RAM, x86_64.
- Python 3.12.10 (Homebrew framework build); go1.27.5 darwin/amd64. Upstream freehand pinned 67a9683.
- `bin/gohand` 11.96 MB (darwin/amd64); `bin/gohand-linux-amd64` 8.0 MB (static).
- Load: a Terminal-Bench run was in progress on the machine (load average 5 to 6 during the memory runs, about 10 to 11
  during the startup runs). RSS is not much affected by load; startup times are, and I did not wait for the run to finish.
  The Go startup spread was tight (88 to 95 ms); Python had one 621 ms outlier among 15.

## Peak RSS (MiB), agent process
| Scenario | Python min / median / max | Go min / median / max | Tree total median (Py / Go) | Wall median s (Py / Go) |
|---|---|---|---|---|
| hello_idle: 1 turn, no tools | 36.4 / 37.1 / 37.5 | 7.9 / 8.0 / 8.4 | 37.1 / 8.0 | 0.41 / 0.14 |
| bash30: 30 turns, one bash call each | 44.0 / 45.6 / 46.5 | 13.2 / 13.4 / 13.8 | 47.6 / 15.3 | 2.62 / 1.10 |
| out4mb: one bash call printing 4 MiB | 59.9 / 60.1 / 61.5 | 40.4 / 40.6 / 41.0 | 60.1 / 40.6 | 0.50 / 0.21 |
| compaction200: 200 bash turns x ~2 KB | 49.5 / 50.0 / 50.8 | 14.2 / 14.2 / 14.4 | 52.1 / 16.4 | 8.25 / 2.76 |
| stream5mb: one 5 MiB streamed text delta | 75.9 / 79.5 / 82.3 | 49.4 / 52.1 / 53.4 | 79.5 / 52.1 | 0.93 / 0.54 |

Ratios of medians (Go / Python): 0.22, 0.29, 0.68, 0.28, 0.66. All runs exited 0 on both sides.

Scenario notes:
- compaction200: the fake server reports `input_tokens = 1000 + request index`, so the threshold is set to 1100 tokens.
  Compaction fires once the index passes 100 and then repeatedly (66 compaction archives per run on both sides, ~135 tool
  turns before the script ran out). It is a repeated-compaction stress case, not a single compaction.
- out4mb and stream5mb: Go holds roughly 40 to 50 MiB above its idle figure. I did not profile why; presumably the payload is held in several copies
  (buffer, string, transcript). Go is only about 1.5x smaller here versus 3 to 4.5x in the small scenarios, and the
  absolute gap to Python is about 20 to 27 MiB.

## Startup to first model request
| | min | median | max |
|---|---|---|---|
| Python Freehand | 313 ms | 322 ms | 621 ms |
| gohand (Go) | 88 ms | 91 ms | 95 ms |

Python time includes interpreter start and importing the runtime modules (stdlib only on this provider path).

## Install footprint
| Item | Size | How determined |
|---|---|---|
| gohand binary (darwin/amd64) | 11.96 MB | `stat` |
| gohand binary (linux/amd64, static) | 8.0 MB | `ls -l` |
| Freehand runtime `.py` files | 265 KiB | sum of `../freehand/src/freehand/runtime/*.py` |
| Python interpreter + stdlib (base prefix) | 71.6 MB | `du -sk` of `sys.base_prefix` (includes stdlib tests, tkinter, idle; the actual need is smaller) |
| `parity/.venv` total | 70.8 MB | `du -sk` |
| anthropic SDK + its direct dependencies | about 39 MB | `du -sk` over anthropic, pydantic, pydantic_core, anyio, jiter, httpx2, httpcore2, h11, idna, sniffio, typing_*, annotated_types, docstring_parser, certifi |

The venv is the parity test venv, so it also holds pytest, cryptography, google-auth, rich, prompt_toolkit etc. that the
agent runtime does not need. Runtime imports (checked in `runtime/*.py`): stdlib only for the Responses and Chat
providers; `anthropic` is imported lazily and only for `provider=anthropic`; `google.auth` only for Google ADC. So the
minimum Python footprint for the default path is the interpreter plus 265 KiB; with the Anthropic provider add about 39 MB.
The `freehand` package as installed (including the CLI, web UI assets and metadata, not just the runtime) is 4.4 MB
in the upstream source tree, and requires `prompt_toolkit`, `rich` and `anthropic` per its pyproject. Go has no runtime
dependency beyond the binary.

## Caveats
- Host-only, macOS Intel; Linux/container RSS will differ (allocator, shared library accounting). Docker was not used,
  to stay clear of the running benchmark's containers.
- RSS counts resident pages including shared library pages mapped by the Python framework; the Python figure includes
  interpreter and stdlib module memory that Go's static binary does not have.
- Fake model server is local and instant, so wall times show harness overhead, not real latency. Wall times in the
  memory table were taken under concurrent load.
- Only the Responses API path was measured; Chat and Anthropic providers (which import the SDK in Python) would widen
  the Python figure and were not run.
- `ps` sampling is coarse (about 20 ms plus `ps` run time); the tree column is a lower bound.

# Status

This is what I have done so far, and it is all still in progress: the headless runtime path of Freehand is ported
(`python3 src/agent.py` driven by `run.sh`, pinned at upstream `67a9683`) — the agent loop, the openai-chat, Responses
and Anthropic providers, auth, the bash tool, compaction, call tracing — and checked against the Python original with
golden vectors and 283 scripted differential sessions (macOS and Linux).

Still in progress: the Copilot provider (selecting it returns an error for now); the interactive loop pieces
(observer, hooks, inbox, `switch_api`, `tools_gate`) and WebSocket steering for the Responses provider, whose package
code (`wsclient` and the others) exists and is covered by golden/unit tests but is not wired into the loop yet; and the
TUI, web, desktop, ACP and MCP parts. I will keep updating this as they land.

## Behavioural notes
- Python raises on integers above 4300 digits and on lone surrogates when writing JSON; Go does not (ALLOWLIST A-004
  and neighbouring rows).
- TLS error text differs (Python `CERTIFICATE_VERIFY_FAILED` vs Go `x509: ...`), and proxy / localhost exemption
  details differ between the two HTTP stacks.
- Anthropic streaming partial tool JSON follows Python's jiter semantics; the error text for invalid JSON is approximated.
- Differences in meta (`src_hash`, `version`), traces, UUIDs, timestamps and wall-clock durations are normalised:
  see [parity/ALLOWLIST.md](../parity/ALLOWLIST.md).

## What has been run
- Parity is checked offline against fake servers. Only `openai-chat` (GLM-5 through an OpenAI-compatible endpoint) has run against a real
  endpoint; Responses, Anthropic, ChatGPT OAuth and Google ADC have not been tried live.
- Golden vectors were recorded on macOS. The differential suite passes on macOS and on Linux (GitHub Actions, ubuntu).
  The static linux/amd64 binary also ran the benchmark tasks in containers; `E2BIG` handling on Linux is untested.
- 47 of Freehand's runtime tests are skipped because they reach into the Python process (covered by layers 1 and 2).
- Benchmark results are small (one trial, 5 tasks per section) and say nothing about statistical superiority.

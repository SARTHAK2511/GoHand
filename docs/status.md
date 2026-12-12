# Status

I ported Freehand's runtime, pinned at upstream `67a9683`: the headless entry (`python3 src/agent.py` driven by
`run.sh`), the agent loop with the interactive entry points the terminal and web interfaces use (observer, hooks, inbox,
`switch_api`, `tools_gate`), the openai-chat, Responses (HTTP and WebSocket steering), Anthropic and Copilot providers,
auth, the bash tool, compaction and call tracing. It is checked against the Python original with golden vectors and 375
scripted differential sessions (macOS and Linux). The interactive entry points are driven by `gohand drive <plan.json>`
in the parity harness; the headless binary never calls them, as in Python.

Next: the TUI, web, desktop, ACP and MCP interfaces. I will keep updating this as they land. `gohand` carries `login`, `logout`, `status`,
`models`, `trace` and `copilot` subcommands for the parts of Freehand's command line that serve the runtime.

## Behavioural notes
- Python raises on integers above 4300 digits and on lone surrogates when writing JSON; Go does not (ALLOWLIST A-004
  and neighbouring rows).
- TLS error text differs (Python `CERTIFICATE_VERIFY_FAILED` vs Go `x509: ...`), and proxy / localhost exemption
  details differ between the two HTTP stacks.
- The Copilot bridge is launched like the oracle does it (`python -u -m freehand.copilot_bridge`, inheriting the working
  directory and environment, copilot.py:102); I kept that for parity and did not harden it. It needs
  `FREEHAND_COPILOT_PYTHON` to name an interpreter (ALLOWLIST A-C01).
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

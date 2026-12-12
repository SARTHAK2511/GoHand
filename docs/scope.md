# Scope and known differences

GoHand is a faithful, parity-verified port of Freehand's **headless runtime path** (`python3 src/agent.py` driven by
`run.sh`), pinned at upstream `67a9683`. It is not a complete 1:1 port of Freehand.

## Out of scope
- The Copilot provider (needs a native runtime): selecting it returns an error.
- TUI, web UI, desktop app, ACP server, MCP.

## Ported but not wired
Observer, hooks, inbox, `switch_api`, `tools_gate` and WebSocket steering for the Responses provider (`wsclient`) are
ported at package level and covered by golden/unit tests, but nothing in the headless entry point reaches them.

## Known differences
- Python raises on integers above 4300 digits and on lone surrogates when writing JSON; Go does not (ALLOWLIST A-004
  and neighbouring rows). Python crashes there, so there is no behaviour to match.
- TLS error text differs (Python `CERTIFICATE_VERIFY_FAILED` vs Go `x509: ...`), and proxy / localhost exemption
  details differ between the two HTTP stacks.
- Anthropic streaming partial tool JSON follows Python's jiter semantics; the error text for invalid JSON is approximated.
- Differences in meta (`src_hash`, `version`), traces, UUIDs, timestamps and wall-clock durations are normalised:
  see [parity/ALLOWLIST.md](../parity/ALLOWLIST.md).

## Verification limits
- Parity is checked offline against fake servers. Only `openai-chat` (GLM-5 through an OpenAI-compatible endpoint) has run against a real
  endpoint; Responses, Anthropic, ChatGPT OAuth and Google ADC have not been tried live.
- Golden vectors were recorded on macOS. The static linux/amd64 binary ran the benchmark tasks in containers but was
  not run through the differential suite in a container; `E2BIG` handling on Linux is untested.
- 47 of Freehand's runtime tests are skipped because they reach into the Python process (covered by layers 1 and 2).
- Benchmark results are small (one trial, 5 tasks per section) and say nothing about statistical superiority.

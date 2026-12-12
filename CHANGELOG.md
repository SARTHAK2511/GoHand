# Changelog

All notable changes to GoHand are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- The interactive pieces of the agent (observer, hooks, inbox, `switch_api` including Anthropic, tools gate), Responses WebSocket steering, the Copilot provider and its `gohand copilot` commands, `gohand login|logout|status|models|trace`, and `gohand drive <plan.json>` for the parity harness. 375 differential sessions.

### Changed
- Docs: replaced the scope page with `docs/status.md` and a Status section in the README: what is done so far and what is still in progress.

## [0.1.0] - 2026-12-12

### Added
- First public release (formerly *barehand*): Go port of Freehand's headless runtime at upstream `67a9683`: loop,
  Responses / Chat Completions / Anthropic providers, ChatGPT OAuth and Google ADC, compaction, the `bash` tool,
  state files and the `run.sh` contract.
- Parity verifier (`make parity`): golden vectors, 283 differential sessions, Freehand's runtime tests on the Go binary.
- Harbor adapter, benchmark reports and memory/startup measurements.

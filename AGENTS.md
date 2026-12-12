# AGENTS.md

GoHand: unofficial Go port of Microsoft Freehand's headless runtime, pinned at upstream `67a9683`.

- Python Freehand (`../freehand`, read-only, never edit) is the oracle: match it exactly, quirks included.
- Layout: `cmd/gohand` entry point; `internal/*` packages (loop, providers/*, bashtool, shellenv, compaction,
  progress, calltrace, auth, wsclient, jsonx, pyx, textutil); `parity/` verifier; `bench/` Harbor adapter; `docs/`.
- Fast checks: `go vet ./... && go test ./internal/...`. Full verifier: `make parity` (slow; write output to
  `parity/logs/`, read the tail and `parity/STATUS.md`). It must exit 0.
- Golden vectors are generated from the Python runtime (`make golden`); do not hand-edit `parity/golden/*.json`.
- A tolerated difference needs a row in `parity/ALLOWLIST.md` in the same change.
- Standard library only; no new dependencies.
- Never write API keys, `.env` contents or absolute home paths into files, logs or commits. Keys come from env vars.
- Status and behavioural notes: `docs/status.md`. Design: `docs/design.md`.

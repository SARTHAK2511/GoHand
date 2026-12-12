## Linked issue
<!-- Fixes #<number>, or say why this small fix needs none. -->

## What changed (Before / After)

## How you verified it
<!-- Tests added or run; paste the tail of `make parity` / parity/STATUS.md if behaviour changed. -->

## Checklist
- [ ] AI disclosure: <!-- "No AI used" or "AI-assisted (personally tested and verified)" -->
- [ ] `go vet ./... && go test ./internal/...` pass; `make parity` exits 0 for behaviour changes
- [ ] Behaviour matches Python Freehand at the pinned commit, or an ALLOWLIST row is added
- [ ] No keys, `.env` contents or personal paths

# Contributing

Thanks for helping. GoHand has one rule: **Python Freehand (pinned at `67a9683`) is the oracle.** A change must keep
`make parity` green. Do not "improve" behaviour that differs from Python; if a difference is unavoidable, add a row to
[parity/ALLOWLIST.md](parity/ALLOWLIST.md) in the same change, with a justification.

By contributing you agree your contribution is licensed under the [MIT License](LICENSE). Please follow the
[Code of Conduct](CODE_OF_CONDUCT.md). Open an issue first for anything larger than a small fix.

## Setup
- Go (see `go.mod`), `uv` and Python 3.12 for the parity tooling, and a checkout of
  https://github.com/microsoft/FreeHand at commit `67a9683` in `../freehand` (read-only; never edit it).

## Before you open a PR
```bash
go vet ./... && go test ./internal/...     # fast
make parity                                # full verifier; slow, output in parity/logs/
```
- No new dependencies without a reason (the binary is standard-library only).
- Never commit keys, `.env` files, absolute home paths or personal data. `scripts/check-secrets.sh` is a quick check.
- Leave `CHANGELOG.md` to maintainers unless asked.
- Say whether AI tools were used and that you tested the result.

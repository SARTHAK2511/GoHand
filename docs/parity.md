# Parity verification

`make parity` builds the binary, runs three layers offline and writes `parity/STATUS.md`; it exits non-zero on any
failure or missing layer. It needs the pinned upstream at `../freehand` (commit `67a9683`, never edited) and `uv`
(it creates `parity/.venv`). Full details, binary contract and runtime-test plumbing: [parity/README.md](../parity/README.md).

Layers: (1) golden vectors from the Python runtime reproduced by Go tests; (2) 283 differential sessions through both
implementations with a normalised diff; (3) Freehand's own runtime tests against the Go binary.
Tolerated differences live only in [parity/ALLOWLIST.md](../parity/ALLOWLIST.md). The original design and rules are in
[design.md](design.md); scope limits in [scope.md](scope.md).

Python Freehand is the oracle: match it exactly, including quirks; do not "improve" behaviour.

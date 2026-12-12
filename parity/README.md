# parity: the verifier

`make parity` (offline, $0) builds `bin/gohand`, runs the three layers, writes `parity/STATUS.md`, exits non-zero
on any failure or missing layer. Heavy output lives in `parity/logs/` (gitignored). Needs `parity/.venv`
(`make venv`, automatic) and the pinned upstream at `../freehand` (67a9683, checked by `common.check_pin`; never edited).

| layer | what | where |
|---|---|---|
| 1 golden vectors | Python runtime's functions, inputs to outputs, reproduced by Go tests | `gen_golden.py`, `golden/*.json`, `internal/golden` |
| 2 differential | one scripted fake-server session through Python and Go, normalised byte diff | `diff/` (see `diff/README.md`) |
| 3 Freehand tests on Go | tests/test_runtime.py, test_compaction.py, test_providers.py against the binary | `runtime_tests/` |

Tolerated differences: `ALLOWLIST.md`. Anything else is a failure.

## Golden vectors
`parity/.venv/bin/python parity/gen_golden.py [pkg...]` (or `make golden`) regenerates `golden/<pkg>.json`. One
generator function per Go package, registered in `GENERATORS`; case = `{fn, name, args, want}` (format and rules in
the module docstring). Later phases add `gen_<pkg>()` calling the real runtime functions (`runtime_module()`,
`runtime_submodule("compaction")`), commit the JSON, and write `golden.Load(t, "<pkg>")` loops in the package tests.
`jsonx` is done (3645 cases: 9000+ encoder checks over 6 dumps modes, decoder edge cases, float repr).

## Binary contract (what the runners assume)
`gohand` = `python3 src/agent.py`: configured only by `FREEHAND_SESSION` (cwd is the session dir, `log/` and
`.state/` exist, stderr is appended to `log/stderr.log`; both runners emulate run.sh's `cd; mkdir -p log .state;
exec ... 2>> log/stderr.log`), `FREEHAND_HOME`, and the provider key env var. Exit code is the runtime's.

## Runtime tests (layer 3)
`runtime_tests/run.sh [go|python] [pytest args]`; `python` target = self-check of the plumbing (the pinned Python
passes every runtime-scoped test: 70 pass, 0 fail, 45 skipped). The plugin `runtime_target.py` swaps
`fakes.load_runtime` and `fakes.run_runner`. Runtime-scoped = reaches the runtime only via `Agent(h).run()` /
`run_runner(h)`. Any other access (module functions, `Agent.start/submit/load_config`, monkeypatching) skips with
"in-process: ..." (covered by layers 1 and 2 instead); `test_service_presets_configure_chat_sessions` is excluded
as CLI-scoped. Skip counts and reasons are in `logs/runtime_tests.xml`.

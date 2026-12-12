# Differential runner

    parity/.venv/bin/python parity/diff/run_diff.py --go-bin bin/gohand [--session NAME]...
    parity/.venv/bin/python parity/diff/run_diff.py --stub        # Python on both sides: plumbing self-check
    cd parity/diff && ../.venv/bin/python -m pytest test_diffkit.py   # tooling self-tests

Per session and side: fresh session dir (Freehand's `fakes.make_session`), fresh fake server with the same script,
the runtime run to completion. Collected: every HTTP request (path, headers minus User-Agent, lower-cased and
sorted, body), `transcript.json`, `.state/meta.json`, `log/result.md`, `log/journal.jsonl`, `log/stderr.log`,
`log/outputs/*`, `.state/last_error.txt`, files in the work dir, exit code. Normalised (and nothing else, see
ALLOWLIST A-001..A-003): UUIDs and uuid4 hex ids, ISO timestamps, clock/duration number fields (`diffkit.TIME_KEYS`),
`src_hash`/`version`, tmp paths, server URL/port. Compared as text, so formatting differences count. Both sides
run under dirs of equal name length (the session path is in the prompt, hence in content-length).
Results: `parity/logs/diff/results.json`, `<name>/diff.txt`, `<name>/{python,go}.artifacts.json`.

## Adding a session
Create `parity/diff/sessions/<name>.py` exposing `SESSION = Session(...)` (or `SESSIONS = [...]`); fields in
`diffkit.Session`. Use Freehand's fakes: `fakes.FakeResponses`, and `FakeChat`/`FakeAnthropic` from
`fake_providers` (import it inside the module; tests dir is on sys.path). Mirror the scripted sessions in
tests/test_runtime.py, test_compaction.py, test_providers.py (config keys go in `config=`, e.g.
`provider="anthropic", api_key_env="FH_ANTHROPIC_KEY"` plus `env={"FH_ANTHROPIC_KEY": "sk-ant-test"}`). The server
factory runs once per side so scripts must be stateless closures. If a new volatile field appears in a diff,
extend `normalise()` AND add an ALLOWLIST row; otherwise fix the Go port.
Existing: `hello` (bash call then finish).

## Interactive sessions (`drive=`)
The oracle's headless `run()` never calls the interactive half of `Agent` (observer, hooks, inbox, steering,
`switch_api`, tools gate, `sync`, session lock, `submit`, `interrupted`): the terminal/web interfaces do. A session with
`drive=[{"op": ...}, ...]` runs a plan of those calls instead: `drive.py` drives the oracle's `Agent` (and
`hooks.attach`/`run_event`), `gohand drive <plan.json>` (internal/loop/drive.go) drives the Go one, and both write
`log/drive.json` (op results, observer events, steer calls), compared with everything else. Ops: `start`, `hooks`,
`observe` (`on`), `observe_raises`, `gate` (`after_ms` | `closed`), `no_gate`, `steer` (`on`), `queue`/`queue_after`
(text, images), `unqueue`, `take_pending` (limit), `take_inbox`, `steered`, `submit` (text, images, clear_cancel),
`cancel`/`cancel_after`, `interrupted`, `switch_api` (model, provider, settings), `add_user_context`, `sync`,
`lock_conflict`, `other_process`/`edit_transcript` (items), `post_turn`, `finish`, `sleep`, `state` (cfg_keys).
User hooks and a two-API fake server are in `sessions/_interactive.py`. Files: observer_cases, hooks_cases, inbox_cases,
switch_api_cases, tools_gate_cases, interactive_cases.
A plan that is one `main` op, `{"op": "main", "steerable": true, "messages": [{"text": "...", "delay": 0.4}]}`, runs the
whole headless runtime (`agent.main()` / `loop.MainWith`) as an interface that types into it: `steerable` is set and each
message is sent through `queue_message` once a steerable call is running, `delay` seconds later (`drive.py:run_main`,
`runMain` in drive.go). No `log/drive.json`; the exit code is the runtime's. Used by `ws_steer_*` (sessions/ws_steer.py,
with the WebSocket fake in sessions/ws_fake.py), because the headless runtime never sets `steerable`.


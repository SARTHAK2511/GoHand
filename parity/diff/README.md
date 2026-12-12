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

## Driven sessions (an interface that types)
`Session.drive` (e.g. `{"steerable": True, "messages": [{"text": "...", "delay": 0.4}]}`) runs both sides under a
driver instead of the plain binaries: `drivers/py_drive.py` (the Python runtime with `steerable` set and messages sent
through `Agent.queue_message`) against `bin/gohand-drive` (`cmd/gohand-drive`, built next to `bin/gohand` by `make
parity`/`make build`; override with `GOHAND_DRIVE_BIN`). Used by `ws_steer_*` (sessions/ws_steer.py, with the
WebSocket fake in sessions/ws_fake.py), because the headless runtime never sets `steerable`.

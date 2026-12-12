# The goal check

`make verify-goal` is the definition of done. It prints a checklist, writes [GOAL_STATUS.md](GOAL_STATUS.md) (PASS or
FAIL per check, with evidence) and exits non-zero if any check fails. The default scope is the port goal; the benchmark goal is a separate run (`SCOPE=bench`). A local `make parity` rerun happens first unless FAST=1 or the scope has no P checks. It reads existing artefacts and never reruns the
benchmark.

    make verify-goal            # SCOPE=port (default): P1-P6 + R1-R3 decide the exit code; B1-B4 print SKIPPED (benchmark goal)
    make verify-goal SCOPE=bench  # the benchmark goal: B1-B4 + R1-R3 (P1-P6 print SKIPPED (port goal))
    make verify-goal SCOPE=all  # every check
    make verify-goal FAST=1     # (any scope) skips the local parity rerun; P5 relies on the GitHub runs
    make verify-goal BUDGET=80  # spend cap in USD (default 100)

Checks are independent; each has a stable ID. The script is `scripts/verify_goal.py` (stdlib), with fixture tests in
`scripts/test_verify_goal.py` (run by `make test`).

| ID | What it requires |
|---|---|
| P1 | `parity/inventory.toml` maps every function, class and method (public and private) in the oracle's `runtime/*.py` to an existing Go symbol (checked with `go/parser` by `scripts/gosyms`). Any unmapped, `pending` or `unported` entry fails. |
| P2 | Each mapped Go symbol is reachable from `cmd/gohand` (static call-graph approximation); entries marked `wire = "loop"` (interactive features) must also be referenced directly from `internal/loop`. An entry with `dead_in_oracle = "reason"` is exempt: nothing in the pinned runtime calls that function (only a test or no one), so no path reaches it. |
| P3 | Each of `observer_ hooks_ inbox_ switch_api_ tools_gate_ ws_steer_ copilot_` has at least 3 differential sessions, and `parity/STATUS.md` shows all sessions passing. |
| P4 | Skipped Freehand runtime tests: 0, or each listed with a justification in `parity/runtime_tests/skips.toml` and within the configured max. |
| P5 | `make parity` RESULT is PASS (not with FAST=1), and the latest GitHub `Parity` and `CI` runs on HEAD succeeded on ubuntu. A run on an older commit counts if HEAD differs only in docs. |
| P6 | Every port item in the README Status checklist is ticked; no "in progress"/"pending" wording in README or `docs/status.md`. One unticked bullet, "Full Terminal-Bench 2.0 results", is allowed because it belongs to the benchmark goal. |
| B1 | `docs/results/results.json` lists every Terminal-Bench 2.0 dataset task with, per harness, reward, class, tokens, real cost and wall time; each task is run on both harnesses or listed in `bench/tb2_skipped.txt` with a reason. |
| B2 | GoHand harness-caused failures are 0; the Freehand count is reported. |
| B3 | Real-price cost (GLM-5 at $1.00 / $3.20 per 1M tokens) of the counted trials is within BUDGET, and the report states it. The flat status-line meter is shown but not used. |
| B4 | The report was generated after the newest trial and from HEAD (or a docs-only descendant). |
| R1 | Clean working tree (ignoring GOAL_STATUS.md itself); no tracked `.pyc`/`.log`/`.bak`/`.orig`/archives or backup/archive dirs; `.gitignore` covers `bin/`, `dist/`, `bench/jobs*/`, logs. |
| R2 | Every commit and tag on HEAD uses the project noreply identity; `git config user.email` matches; `scripts/check-secrets.sh` passes; no personal domain or home path in the tree. |
| R3 | README, docs, CHANGELOG and release workflow avoid the banned phrases listed in the script (`WORDING_BAD`). |

## Working on a failing check

- P1: run `parity/.venv/bin/python scripts/verify_goal.py --gen-inventory` after the oracle pin changes (it appends new
  symbols as `pending`). Replace `pending` with `go = "internal/pkg.Type.Method"`. Mappings are claims that a human or
  reviewer confirms; the script proves only that the Go symbol exists and is wired.
- B1 to B4: `make report` regenerates REPORT.md and `results.json` from `bench/jobs/*-tb2` and stamps the commit.
- Use `--only P1,B3 --no-write` to run a subset.

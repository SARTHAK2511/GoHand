# bench/archive
Evidence from non-counted runs, kept small on purpose:
- `smoke/` — smoke test (1 task per harness) before the full run.
- `bun_tls_failure/` — `bun-sourcemap-leak` failing identically on both harnesses (no CA bundle in the task image), before the CA-bundle injection.
Superseded full passes (first run, two uniform reruns, the interim freecad swap) were deleted; their tracked files are in git history before the cleanup commit. The counted run lives in `bench/jobs/` (git-ignored) and is summarised in `bench/results/REPORT.md`.

# Benchmarks

`bench/` holds a Harbor (0.22.0) adapter, `GoHandAgent` in `bench/adapter.py`, which uploads the static linux/amd64
binary into the task container and runs it like Freehand's own Harbor integration does. Both harnesses use the same CA
bundle mixin (`bench/cabundle.py`) and settings.

```bash
make bench-oracle   # oracle agent on one task (checks the task setup)
make bench-smoke    # one task per harness
make bench          # tasks in bench/tasks.txt for both harnesses (sanity: bench/run_sanity.sh, TB 2.0: bench/run_tb2.sh)
make report         # regenerate docs/results/REPORT.md from bench/jobs
python bench/memory/measure.py   # RSS/startup, see docs/results/MEMORY.md
```

Needs Docker, Harbor in `bench/.venv`, Terminal-Bench datasets in `bench/datasets/` and the pinned upstream at
`../freehand`. The key comes from an env file outside the repo (`GOHAND_ENV_FILE`, exporting the key env var that `bench/run_tasks.sh` reads); it is
passed to the container with `--ae` and never logged. `GOHAND_DOCKER_CONFIG` can point at a credential-free Docker
config if the Docker Desktop credential helper hangs. Results and caveats: [results/REPORT.md](results/REPORT.md),
[results/MEMORY.md](results/MEMORY.md). `bench/archive/` keeps small evidence from runs that are not counted.

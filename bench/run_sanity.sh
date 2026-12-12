#!/usr/bin/env bash
# Runs the custom sanity tasks on both harnesses, one trial at a time, same config as run_tasks.sh.
# usage: bench/run_sanity.sh   (from repo root). Jobs: bench/jobs/{freehand,gohand}-sanity; logs: bench/logs/.
cd "$(dirname "$0")/.." || exit 2
T="csv-top3 fix-inventory shell-spec config-report"
for h in freehand gohand; do
  DATASET=bench/sanity_tasks JOBTAG=sanity bench/run_tasks.sh $h $T
done
echo SANITY_RUNS_FINISHED > bench/logs/sanity.done

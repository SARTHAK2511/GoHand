#!/usr/bin/env bash
# Terminal-Bench 2.0 subset (bench/tasks_tb2.txt) on both harnesses, one trial at a time. Jobs: bench/jobs/{freehand,gohand}-tb2.
cd "$(dirname "$0")/.." || exit 2
T=$(grep -v '^#' bench/tasks_tb2.txt | tr '\n' ' ')
for h in freehand gohand; do DATASET=bench/datasets/terminal-bench-2/terminal-bench-2 AGENT_CAP_SEC=3600 JOBTAG=tb2 bench/run_tasks.sh $h $T; done
echo TB2_RUNS_FINISHED > bench/logs/tb2.done

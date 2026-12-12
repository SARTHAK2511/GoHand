#!/usr/bin/env bash
# usage: [DATASET=bench/sanity_tasks] [JOBTAG=sanity] bench/run_tasks.sh <freehand|gohand|oracle> <task>...   (run from the repo root; one harbor invocation per task)
# The key comes from `source $GOHAND_ENV_FILE (default ~/barehand/.env.llm)` (PORTKEY_API_KEY) and is passed with --ae; never echoed.
set -u
# Docker Desktop's credential helper hangs on this Mac; public pulls need no creds.
export DOCKER_CONFIG=${GOHAND_DOCKER_CONFIG:-$HOME/barehand/dockercfg} DOCKER_HOST=unix://$HOME/.docker/run/docker.sock
harness=$1; shift
cd "$(dirname "$0")/.." || exit 2
mkdir -p bench/logs bench/jobs
HB=bench/.venv/bin/harbor
DS=${DATASET:-bench/datasets/terminal-bench}
JOB=${harness}${JOBTAG:+-$JOBTAG}
rc=0
if [ "$harness" = oracle ]; then
  for t in "$@"; do
    "$HB" run -p "$DS/$t" -a oracle -n 1 --delete -o "bench/jobs/oracle${JOBTAG:+-$JOBTAG}" > "bench/logs/oracle${JOBTAG:+-$JOBTAG}-$t.log" 2>&1 || rc=1
  done
  exit $rc
fi
set +x
# shellcheck disable=SC1090
source "${GOHAND_ENV_FILE:-$HOME/barehand/.env.llm}"
[ -n "${PORTKEY_API_KEY:-}" ] || { echo "PORTKEY_API_KEY not set" >&2; exit 2; }
case $harness in
  # freehand = upstream FreehandAgent + CA-bundle mixin (bench/cabundle.py); gohand = GoHandAgent + same mixin
  freehand) agent=adapter:FreehandCAAgent ;;
  gohand) agent=adapter:GoHandAgent ;;
  *) echo "unknown harness $harness" >&2; exit 2 ;;
esac
export PYTHONPATH="$PWD/bench${PYTHONPATH:+:$PYTHONPATH}"
for t in "$@"; do
  # AGENT_CAP_SEC (e.g. 3600): scale the agent timeout multiplier per task so the cap is that many seconds regardless of the
  # task's own agent timeout (TB4 tasks use 28800 s x 0.125 = 3600 s; TB 2.0 tasks have 600-7200 s so 0.125 would cut them to ~2 min).
  mult=0.125
  [ -n "${AGENT_CAP_SEC:-}" ] && mult=$(python3 -c "import sys,tomllib;d=tomllib.load(open(sys.argv[1],'rb'));print(round(float(sys.argv[2])/d['agent']['timeout_sec'],6))" "$DS/$t/task.toml" "$AGENT_CAP_SEC")
  "$HB" run -p "$DS/$t" -a "$agent" -m zai.glm-5 \
    --ak provider=openai-chat --ak api_base=https://api.portkey.ai/v1 --ak api_key_env=PORTKEY_API_KEY \
    --ak max_cost_usd=15 --ae "PORTKEY_API_KEY=$PORTKEY_API_KEY" \
    --ae SSL_CERT_FILE=/tmp/gohand-cacert.pem --ae REQUESTS_CA_BUNDLE=/tmp/gohand-cacert.pem --ae CURL_CA_BUNDLE=/tmp/gohand-cacert.pem \
    -n 1 --agent-timeout-multiplier "$mult" --verifier-timeout-multiplier 3 --delete -o "bench/jobs/$JOB" \
    > "bench/logs/$JOB-$t.log" 2>&1 || { echo "harbor failed for $JOB/$t (see bench/logs/$JOB-$t.log)" >&2; rc=1; }
done
exit $rc

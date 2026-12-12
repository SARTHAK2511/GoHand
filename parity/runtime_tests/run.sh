#!/usr/bin/env bash
# Run Freehand's runtime-scoped tests against the target (go|python). Usage: run.sh [target] [extra pytest args]
# Output: parity/logs/runtime_tests.xml (junit) and runtime_tests.log. Exit status is pytest's.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; PARITY="$(dirname "$HERE")"; REPO="$(dirname "$PARITY")"
TARGET="${1:-go}"; shift || true
UP="${FREEHAND_UPSTREAM:-$REPO/../freehand}"
mkdir -p "$PARITY/logs"
export GOHAND_TARGET="$TARGET" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE:$UP/src:$UP/tests"
cd "$UP" || exit 2
exec "$PARITY/.venv/bin/python" -m pytest -p runtime_target -p no:cacheprovider -q -o addopts= \
  --junitxml="$PARITY/logs/runtime_tests.xml" -rs \
  tests/test_runtime.py tests/test_compaction.py tests/test_providers.py "$@" > "$PARITY/logs/runtime_tests.log" 2>&1

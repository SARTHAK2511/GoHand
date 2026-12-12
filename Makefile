# gohand. `make parity` is the verifier (offline, $0); see docs/design.md and parity/README.md.
SHELL := /bin/bash
PY := parity/.venv/bin/python
BIN := bin/gohand
LOGS := parity/logs

.DEFAULT_GOAL := help
.PHONY: help parity golden test build venv vet bench-venv bench-oracle bench-smoke bench report verify-goal clean

help: ## list targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/'

# Everything runs even if an earlier layer fails, so STATUS.md covers all layers; status.py sets the exit code.
parity: venv ## run the full offline verifier
	@mkdir -p $(LOGS) bin
	@rm -f $(LOGS)/go_test.json $(LOGS)/runtime_tests.xml $(LOGS)/diff/results.json
	@go build -o $(BIN) ./cmd/gohand > $(LOGS)/build.log 2>&1 && go build -o $(dir $(BIN))gohand-drive ./cmd/gohand-drive >> $(LOGS)/build.log 2>&1 || echo "go build failed: see $(LOGS)/build.log"
	@go test -json ./... > $(LOGS)/go_test.json 2> $(LOGS)/go_test.err || true
	@$(PY) parity/diff/run_diff.py --go-bin $(abspath $(BIN)) > $(LOGS)/diff.log 2>&1 || true
	@GOHAND_BIN=$(abspath $(BIN)) parity/runtime_tests/run.sh go || true
	@$(PY) parity/status.py

golden: venv ## regenerate golden vectors from Python
	$(PY) parity/gen_golden.py

# Unit tests of the Go packages and of the parity tooling itself (not the parity verdict).
test: venv ## go vet, go test and parity tooling tests
	go vet ./...
	go test ./...
	cd parity/diff && ../../$(PY) -m pytest -q -p no:cacheprovider test_diffkit.py
	$(PY) -m pytest -q -p no:cacheprovider scripts/test_verify_goal.py

build: ## build bin/gohand and the static linux/amd64 binary
	@mkdir -p bin
	go build -o $(BIN) ./cmd/gohand
	go build -o bin/gohand-drive ./cmd/gohand-drive
	CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags "-s -w" -o bin/gohand-linux-amd64 ./cmd/gohand

# parity/.venv: Python 3.12 + pytest + the pinned runtime's third-party deps (the runtime itself is imported from ../freehand/src).
venv:
	@test -x $(PY) || (uv venv --python 3.12 parity/.venv -q && VIRTUAL_ENV=parity/.venv uv pip install -q "pytest>=8" "anthropic>=1.13,<2" prompt_toolkit rich "google-auth[requests]>=2,<3")

TASKS := $(shell grep -v '^\s*\#' bench/tasks.txt | grep -v '^\s*$$')
SMOKE := $(firstword $(TASKS))

# Editable install of the pinned upstream runtime (+ adapter import check); --no-deps: Harbor's venv already has what it needs.
bench-venv:
	@bench/.venv/bin/python -c "import freehand.integrations.harbor" 2>/dev/null || VIRTUAL_ENV=bench/.venv uv pip install -q -e ../freehand --no-deps
	@bench/.venv/bin/python bench/test_adapter.py

bench-oracle: bench-venv ## oracle agent on one task
	bench/run_tasks.sh oracle $(SMOKE)

bench-smoke: build bench-venv ## one task per harness
	@mkdir -p bench/logs
	bench/run_tasks.sh freehand $(SMOKE)
	bench/run_tasks.sh gohand $(SMOKE)

bench: build bench-venv ## run the benchmark subset on both harnesses
	@mkdir -p bench/logs
	-bench/run_tasks.sh freehand $(TASKS)
	-bench/run_tasks.sh gohand $(TASKS)

report: bench-venv ## regenerate docs/results/REPORT.md and results.json (BUDGET=usd)
	bench/.venv/bin/python bench/report.py $(if $(BUDGET),--budget $(BUDGET))

# The goal check: prints a checklist, writes docs/GOAL_STATUS.md, exits non-zero on any failure (docs/goal.md).
# FAST=1 skips the local `make parity` rerun; BUDGET=<usd> sets the spend cap (default 100).
verify-goal: venv ## check the project goal mechanically (FAST=1, BUDGET=usd)
	@$(PY) scripts/verify_goal.py $(if $(FAST),--fast) $(if $(BUDGET),--budget $(BUDGET))

clean: ## remove bin and parity logs
	rm -rf bin $(LOGS)

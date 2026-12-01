# Managed by the plugin manager: do not edit. Own targets and variables belong into CUSTOM.mk.
export PYTHONDONTWRITEBYTECODE := 1
PYTHON ?= python3
SOURCE ?= .
TEST_GROUP ?=
RUFF ?= ruff
TARGET ?= claude
DRY_RUN ?= 0
.SUFFIXES:
.DEFAULT_GOAL := help
.PHONY: help sync check test verify lint ruff quality quality-fix install-local
help:
	@echo 'sync / check          Generate / validate the host catalogs from marketplace.json'
	@echo 'test                  Deterministic tests; TEST_GROUP=<name> selects a component'
	@echo 'verify                Read-only structure checks; REVIEW=1 also collects the scope evidence'
	@echo 'lint                  Ruff rules (ruff check); RUFF=<command> selects the tool'
	@echo 'ruff                  Ruff formatting check (ruff format --check)'
	@echo 'quality               lint and ruff'
	@echo 'quality-fix           Apply ruff check --fix and ruff format'
	@echo 'install-local         Install the local plugin checkouts, TARGET=claude|codex, DRY_RUN=1; then a new host session'
sync:
	$(PYTHON) scripts/marketplace.py sync
check:
	$(PYTHON) scripts/marketplace.py check
test:
	$(PYTHON) -B scripts/run_tests.py --kind deterministic $(if $(TEST_GROUP),--group "$(TEST_GROUP)",)
verify:
	$(PYTHON) scripts/verify/structure.py --source "$(SOURCE)"
	$(PYTHON) scripts/verify/standards.py --source "$(SOURCE)"
	$(PYTHON) scripts/verify/docs.py --source "$(SOURCE)"
	$(if $(filter 1,$(REVIEW)),$(PYTHON) scripts/verify/scope.py --source "$(SOURCE)",)
lint:
	$(RUFF) check .
ruff:
	$(RUFF) format --check .
quality: lint ruff
quality-fix:
	$(RUFF) check --fix .
	$(RUFF) format .
install-local:
	$(PYTHON) scripts/local_plugins.py install-local --target "$(TARGET)" $(if $(filter 1,$(DRY_RUN)),--dry-run,)

# Own targets of this repository; optional.
-include CUSTOM.mk

export PYTHONDONTWRITEBYTECODE := 1
PYTHON ?= python3
SOURCE ?= .
TEST_GROUP ?=
RUFF ?= ruff
CLI ?= claude
.SUFFIXES:
.DEFAULT_GOAL := help
.PHONY: help sync check test verify lint ruff quality quality-fix test-behavior install-hooks
help:
	@echo 'sync / check          Generate / validate the committed host metadata'
	@echo 'test                  Deterministic tests; TEST_GROUP=<name> selects a component'
	@echo 'verify                Read-only structure checks'
	@echo 'lint                  Ruff rules (ruff check); RUFF=<command> selects the tool'
	@echo 'ruff                  Ruff formatting check (ruff format --check)'
	@echo 'quality               lint and ruff'
	@echo 'quality-fix           Apply ruff check --fix and ruff format'
	@echo 'test-behavior         Optional model cases, CLI=claude|codex (may consume credits)'
	@echo 'install-hooks         Activate the pre-commit checks for this clone'
	@echo 'Local installation: run make install-local in the marketplace of this plugin.'
sync:
	$(PYTHON) scripts/plugin.py sync
check:
	$(PYTHON) scripts/plugin.py check
test:
	$(PYTHON) -B scripts/run_tests.py --kind deterministic $(if $(TEST_GROUP),--group "$(TEST_GROUP)",)
verify:
	$(PYTHON) skills/_shared/scripts/verify/structure.py --source "$(SOURCE)"
	$(PYTHON) skills/_shared/scripts/verify/docs.py --source "$(SOURCE)"
lint:
	$(RUFF) check .
ruff:
	$(RUFF) format --check .
quality: lint ruff
quality-fix:
	$(RUFF) check --fix .
	$(RUFF) format .
test-behavior:
	$(PYTHON) -B tests/behavior/run_cases.py --cli $(CLI)
install-hooks:
	git config core.hooksPath githooks

# Own targets of this repository; optional.
-include CUSTOM.mk

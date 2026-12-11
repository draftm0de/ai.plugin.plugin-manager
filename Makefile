# Targets of this repository only. sync, check and verify come from .plugins/*/make.mk.
export PYTHONDONTWRITEBYTECODE := 1
PYTHON ?= python3
SOURCE ?= .
TEST_GROUP ?=
RUFF ?= ruff
CLI ?= claude
CASE ?=
BEHAVIOR_OUTPUT ?=
OUTPUT ?=
LANGUAGES ?=
DEFAULT_LANGUAGE ?=
TITLE ?=
.SUFFIXES:
.DEFAULT_GOAL := help
.PHONY: help test test-native lint ruff quality quality-fix test-behavior test-behavior-skills install-hooks scaffold sync-templates

help:
	@echo 'sync / check          Generate / validate the committed host metadata'
	@echo 'verify                Read-only structure checks'
	@echo 'test                  Deterministic tests; TEST_GROUP=<name> selects a component'
	@echo 'lint                  Ruff rules (ruff check); RUFF=<command> selects the tool'
	@echo 'ruff                  Ruff formatting check (ruff format --check)'
	@echo 'quality               lint and ruff'
	@echo 'quality-fix           Apply ruff check --fix and ruff format'
	@echo 'sync-templates        Update the copies that setup rolls out, and those under .plugins/'
	@echo 'test-behavior         Optional model cases, CLI=claude|codex (may consume credits)'
	@echo 'install-hooks         Activate the pre-commit checks for this clone'
	@echo 'Local installation: run make install-local in the marketplace of this plugin.'
test:
	$(PYTHON) -B scripts/run_tests.py --kind deterministic $(if $(TEST_GROUP),--group "$(TEST_GROUP)",)
test-native:
	$(PYTHON) -B scripts/run_tests.py --kind native $(if $(TEST_GROUP),--group "$(TEST_GROUP)",)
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
test-behavior-skills:
	$(PYTHON) -B tests/behavior/run_skills.py --cli "$(CLI)" $(if $(CASE),--case "$(CASE)",) $(if $(BEHAVIOR_OUTPUT),--output-dir "$(BEHAVIOR_OUTPUT)",)
install-hooks:
	git config core.hooksPath githooks
scaffold:
	@test -n "$(OUTPUT)" || (echo "OUTPUT is required" >&2; exit 2)
	$(PYTHON) -B skills/_shared/scripts/documentation.py scaffold --source "$(SOURCE)" --output "$(OUTPUT)" $(if $(TITLE),--title "$(TITLE)",) $(if $(LANGUAGES),--languages $(LANGUAGES),) $(if $(DEFAULT_LANGUAGE),--default-language $(DEFAULT_LANGUAGE),)
sync-templates:
	$(PYTHON) -B scripts/sync_templates.py

# plugin:plugin-manager
-include .plugins/*/make.mk
# /plugin:plugin-manager

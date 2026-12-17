# Targets of this repository only. sync, check and verify come from .plugins/*/make.mk.
export PYTHONDONTWRITEBYTECODE := 1
PYTHON ?= python3
SOURCE ?= .
RUFF ?= ruff
OUTPUT ?=
LANGUAGES ?=
DEFAULT_LANGUAGE ?=
TITLE ?=
.SUFFIXES:
.DEFAULT_GOAL := help
.PHONY: help quality-fix install-hooks scaffold sync-templates

help:
	@echo 'sync / check          Generate / validate the committed host metadata'
	@echo 'verify                Read-only structure checks'
	@echo 'test                  Tests (target test-coding-agent of the coding-agent engine)'
	@echo 'quality-fix           Apply ruff check --fix and ruff format'
	@echo 'sync-templates        Update the copies that setup rolls out, and those under .plugins/'
	@echo 'install-hooks         Activate the pre-commit checks for this clone'
	@echo 'Local installation: run make install-local in the marketplace of this plugin.'
quality-fix:
	$(RUFF) check --fix .
	$(RUFF) format .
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

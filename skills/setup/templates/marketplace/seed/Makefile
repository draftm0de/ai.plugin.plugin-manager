# The targets of this repository. Those of its plugins come from .plugins/*/make.mk.
.DEFAULT_GOAL := help
.PHONY: help

# `make` without a target only names the shared targets.
help:
	@echo 'Targets, run with make <target>:'
	@sed -n 's/^\([a-z][a-z-]*\): *\1-.*/  \1/p' .plugins/*/make.mk 2>/dev/null | sort -u

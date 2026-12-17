# delivery

Describes the targets of this repository's Makefile and what AGENTS.md says about delivered copies.

- status: approved

<a id="make-targets"></a>
## The Makefile offers test, lint, ruff, quality and sync-templates

- status: approved
- realised: yes
- evidence: Makefile

The Makefile defines test (deterministic tests, optional TEST_GROUP), lint and ruff (ruff check and format check), quality (both), quality-fix, sync-templates, test-behavior and install-hooks, and includes .plugins/*/make.mk for the shared targets.

<a id="ruff-config"></a>
## Ruff targets Python 3.10 with line length 100

- status: approved
- realised: yes
- evidence: pyproject.toml

pyproject.toml configures ruff for Python 3.10 and a line length of 100.

<a id="delivered-copies"></a>
## Delivered copies are changed only at their originals

- status: approved
- realised: no

AGENTS.md states that make.mk, its tools and the modules messages and ensure are copies rolled out by setup, that make sync-templates refreshes them after a change to the originals, and that the copies under .plugins/plugin-manager/make.mk and tools/ are never edited by hand. Whether sync_templates.py does this was not read.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

sync_templates.py and the template files not read; tests not run; code style is only the configuration in pyproject.toml.

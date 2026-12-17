# delivery

Describes the targets of this repository's Makefile and what AGENTS.md says about delivered copies.

- status: approved

<a id="make-targets"></a>
## The Makefile offers quality-fix, sync-templates and install-hooks

- status: approved
- realised: yes
- evidence: Makefile

The Makefile defines quality-fix, sync-templates, install-hooks and help, and includes .plugins/*/make.mk for the shared targets; test, check and test case=<id> come from the engine of Coding Agent (.plugins/coding-agent/make.mk, engine set in .plugins/coding-agent/local.json). The repository holds no CI workflow.

<a id="runner-and-ci-gone"></a>
## The repository has no runner of its own and no CI workflow

- status: approved
- realised: yes
- evidence: Makefile

A git grep over the working tree for run_tests, TEST_GROUP, test-native and dm-verify finds no reference. scripts/run_tests.py, tests/integration/run_tests/, the message code TEST_GROUP_INVALID and the CI workflow .github/workflows/dm-verify.yml do not exist. The Makefile has no test, test-native, lint, ruff or quality target and no TEST_GROUP.

<a id="check-runs-through-engine"></a>
## make check and make test run through the engine of Coding Agent

- status: approved
- realised: yes
- evidence: .plugins/coding-agent/make.mk

An engine run of make check on 2026-12-17 passed (Ruff lint, Ruff format, 55 test case files, 1018 tests, 0 failures) and make verify exited 0. make check runs Ruff lint, Ruff format and the unit, integration and contracts tests; make test runs the tests; make test case=<id> runs one case. make -n test resolves to the engine target test-coding-agent. quality-fix remains for local fixes.

<a id="docs-and-knowledge-current"></a>
## Documentation names the engine call

- status: approved
- realised: yes
- evidence: tests/README.md; AGENTS.md

tests/README.md and AGENTS.md name make test, make verify, make check and case=<id>; no text names run_tests.py or TEST_GROUP. Older run records (docs/handover/communication-standard.md, the limits below) keep naming make quality as it was run then.

<a id="ruff-config"></a>
## Ruff targets Python 3.10 with line length 100

- status: approved
- realised: yes
- evidence: pyproject.toml

pyproject.toml configures ruff for Python 3.10 and a line length of 100.

<a id="delivered-copies"></a>
## Delivered copies are changed only at their originals

- status: approved
- realised: yes
- evidence: AGENTS.md; scripts/sync_templates.py; tests/contracts/test_ensure_delivery.py; tests/contracts/test_communication_standard.py
- replaced: "the modules messages and ensure are copies rolled out by setup" (the modules are now delivered only on explicit request or kept where present, see shared-modules)

AGENTS.md states that make.mk, its tools and the communication standard are delivered copies, that the modules messages and ensure are delivered only on explicit request (ensure.py --module) or kept where present, that make sync-templates refreshes the copies after a change to the originals, and that the copies under .plugins/plugin-manager/make.mk and tools/ are never edited by hand. scripts/sync_templates.py writes the derived copies: the modules, the communication standard, make.mk and the tools. Contract tests compare the derived copies with their originals.

<a id="communication-standard"></a>
## The communication standard has one source and is delivered to every plugin

- status: approved
- realised: yes
- evidence: skills/_shared/references/style.md; scripts/sync_templates.py; skills/setup/scripts/create.py; skills/skill/scripts/skill.py; skills/_plugins/plugin-manager/ensure/ensure.py; tests/contracts/test_communication_standard.py; tests/integration/ensure/test_ensure_versioned.py

skills/_shared/references/style.md (English, host-independent, line `standard-version: 1` within its first five lines) is the only editorial source; the copy under skills/setup/templates/sync/skills/_shared/references/ is derived by make sync-templates and a test fails when it differs. create.py plugin writes it for every new plugin, also without a first skill; skill add writes it when missing and never overwrites; every new SKILL.md refers to it under "Read first". ensure lists a missing copy as create. A differing copy is listed as standard-outdated, standard-changed (same number with another text, or an unreadable number) or standard-newer, by the integer in the first five lines compared numerically. --apply writes none of these three; outdated and changed are replaced only with --apply and the exact path in --only after a separate approval question; a newer copy is never written. This protection applies to versioned copies only (in practice style.md); every other file and the modules keep the update behaviour they had. The package payload of a created plugin holds the file.

<a id="optional-delivery-limits"></a>
## Known limitation of the delivery of the standard

- status: approved
- kind: boundary

The agent-steering texts (the standard, the Read-first lines, the changed flows and the reworded rules) are verified only by static structure checks and deterministic tests, not by a model or host dialogue test; such a test needs its own approval. The documentation pages under .plugins/plugin-manager/docs were not changed and may be outdated. The statement in AGENTS.md is checked by reading, not by a wording test.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Test basis: make test (502 tests), make verify, make check and make quality passed on the working tree at the completion of the task for the communication standard (2026-12-17, run by the executor; the hand-over docs/handover/communication-standard.md records it). Earlier statements of this file about the Makefile were read, not run. sync_templates.py is covered by the contract tests named above.

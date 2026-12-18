# Scope

The project goal on a high level and the record of the initial analysis. The targets are the files under scopes/ and the rows of targets in index.json; no list of them is kept here.

- status: approved

<a id="core-sentence"></a>
## Core sentence

- status: approved

The Plugin Manager is a plugin with which a person creates, develops and maintains plugins and marketplaces in a standardised way, guided by the skills setup, docs, modify, skill and verify; it never commits, pushes, installs or publishes on its own.

<a id="initial-analysis"></a>
## Initial analysis

- status: approved

Sources actually read: README.md (first 60 lines), .plugins/plugin-manager/docs/en/concepts.md, the five skills/*/SKILL.md, skills/_shared/templates/section/AGENTS.md, Makefile, pyproject.toml, tests/README.md, the file list of the repository, AGENTS.md and the two rule files under .plugins/coding-agent/rules/. Not read in full: the Python sources under skills/ and scripts/, the message catalogues, the tests themselves, the templates under skills/setup/templates/. Rule comparison (general.md, python.md, AGENTS.md of the repository): no deviation evidenced. One open question: a text search found user-facing help strings of command line options in skills/setup/scripts/create.py, skills/skill/scripts/skill.py and skills/setup/scripts/setup_state.py written directly in code; these files were not read in full, and it is not decided whether option help counts as a text a person reads under the rule on texts for people. No transition task is proposed, because no deviation is evidenced. Follow-up task request keys: none. The statements describe the current state taken from the skills' own instruction files and the README; product goals beyond those are unconfirmed. No tests, hooks or target programs were run.

<a id="knowledge-navigation"></a>
## Using the knowledge base

- status: approved

Use the [index](index.json) for current responsibilities. Approved scope descriptions define the area. Sections marked as observed describe observed interfaces, without confirming additional requirements. Open questions remain undecided. Evidence paths name sources and relevant checks and do not imply a fresh test run.

The [catalog help question](scopes/messages.md#cli-help) and [module path question](scopes/setup.md#module-path) remain open. See [development references](technical/development.md) for tooling and the [migration record](technical/history/2026-12-18/README.md) for the original approved scopes and historical verification limits.

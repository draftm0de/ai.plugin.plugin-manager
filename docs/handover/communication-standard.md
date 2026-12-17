# Communication standard: hand-over for the Coding Agent

## Binding standard and its source

- The communication standard is `skills/_shared/references/style.md`, written in English as declarative Markdown. It is host-independent: it names no host, product or tool and needs no module.
- It carries the line `standard-version: 1` at the start of a line within its first five lines. The number is compared numerically; a change of the text needs a higher number.
- This file under `skills/` in the Plugin Manager repository is the only editorial source. The copy `skills/setup/templates/sync/skills/_shared/references/style.md` is derived and written by `make sync-templates`; it is never edited by hand, and a contract test fails when it differs byte for byte. The files below `skills/` holding the version line are exactly these two.
- Own, plugin-specific rules stand in other files, not in `style.md`.
- Every skill refers to the standard with the line `../_shared/references/style.md` under the second-level heading `## Read first` (outside code fences). The five skills of the Plugin Manager (setup, docs, modify, skill, verify) do so.

## Delivery and update mechanism

- `create.py plugin` always writes `skills/_shared/references/style.md`, also when no first skill is given, and writes it before the first skill, whose SKILL.md refers to it.
- `skill add` writes the file from the same source when the plugin lacks it, never overwrites an existing one, and every new SKILL.md refers to it under "Read first".
- `ensure.py` delivers the file as a sync template. A missing file is listed as `create`. A copy equal to the delivered text is not listed. A differing copy is listed with its own verb instead of `update`:
  - `standard-outdated <path>`: a lower number in the copy.
  - `standard-changed <path>`: the same number but another text, or a number that cannot be read (no such line, two such lines, or a value that is no integer without leading zero).
  - `standard-newer <path>`: a higher number, for example from a newer Plugin Manager.
- The verbs apply to a sync template whose delivered text holds the line `standard-version: <integer without leading zero>` once within its first five lines, not to a fixed path. In this change only `style.md` is such a versioned copy; every other delivered file and the modules behave as before.
- `--apply` alone never writes any of the three verbs. A copy listed as `standard-outdated` or `standard-changed` is replaced only with `--apply` and exactly `--only skills/_shared/references/style.md`; a prefix such as `skills/_shared` never writes it. A `standard-newer` copy is never replaced, not even with `--only`, so a downgrade cannot happen by mistake.
- The setup flow (`skills/setup/flows/existing.md`, `skills/_shared/references/ensure.md`) offers the replacement of an outdated or changed copy only in one separate approval question for that file alone, never bundled with the question about other files. The question says that own changes in the file are lost and that the person may first ask to see the differences. A newer copy is reported to the person as newer and not offered.

## Rule for optional runtime modules

- The modules `messages` and `ensure` (`skills/_plugins/plugin-manager/<module>/`) are no longer part of the default delivery. `create.py plugin` writes neither, and `ensure.py --skill setup` without `--module` lists no file of a module that the target does not hold. The regular flows hold no module question and `intro_files` no longer names the modules.
- Explicit request: `ensure.py --skill setup --target "<plugin repository>" --module messages` brings the module `messages` and its rule file `.plugins/plugin-manager/rules/messages.md`; `--module ensure` brings `ensure` and, because `ensure` uses `messages` (never the other way round), `messages` too, in the same plan. Run it first without and then with `--apply`; `--only <exact path>` restricts the call.
- This is the entry point for a plugin that has no module: the `ensure.py` of the Plugin Manager installation is run against the plugin repository. The setup skill does it on the request to add the module `messages` or `ensure` to the plugin. It is documented in `skills/setup/flows/existing.md`, `skills/_shared/references/ensure.md`, the README of both modules and the AGENTS section delivered to plugins.
- Only the `ensure.py` of the Plugin Manager installation holds the module templates. The copy of another plugin keeps working for its own templates and refuses `--module` with its own message.
- Modules the target holds are listed as `update` when they differ, as before. Nothing is ever removed; `plugin.json` gets no new field.
- Rule files: `general.md` and `python.md` are delivered as before but are reworded module-neutral (no fixed texts for people in code; failure and stop messages follow the communication standard) and hold no duty to use a module. The detailed rules that need the module stand in `.plugins/plugin-manager/rules/messages.md`. That file is created only when the folder `skills/_plugins/plugin-manager/messages/` exists in the target or `--module` requested it (also as the dependency of `ensure`, in the same plan). Where it exists it stays and is updated like the other rules, and it is never removed. A second run lists nothing.
- Existing plugins keep their modules and their delivered rules until setup updates them.

## Migration steps for existing plugins

1. `skill.py list --root "<plugin repository>"` shows per skill whether it refers to the standard (`refers_to_standard`, with the match described above).
2. For a skill that does not: `skill.py standard --root "<plugin repository>" --name "<skill>" --dry-run`, show the request unchanged and write only after an explicit yes (the same call without `--dry-run`). The command creates `skills/_shared/references/style.md` when it is missing (also when the skill already refers to it), inserts a `## Read first` section with the one line before the first other second-level heading (or at the end of the file) when the section is missing, or appends the line to the section when it lacks it. It plans and writes nothing for a skill that already refers to the standard only when `skills/_shared/references/style.md` exists too; when that file is missing, the command creates it from the source (AC7) and that file is then the only change; it never touches an existing `style.md`; it refuses a SKILL.md it cannot read as a skill and a path that is a link. The only change to a SKILL.md is the inserted lines; a second run changes nothing.
3. An outdated or changed `style.md` is the business of the setup flow: the separate approval question and `--apply --only skills/_shared/references/style.md` as described above. A newer one stays.
4. Modules only on request, as described under the rule for optional runtime modules.

## State relevant for the Coding Agent

- For a plugin project, the Coding Agent reads the standard from the copy in the plugin it works on (`skills/_shared/references/style.md`), not from the Plugin Manager and not from this document. This describes only the current use case for plugin projects. It makes the Coding Agent no dependent of an installed Plugin Manager or of a plugin structure: the Coding Agent must stay usable in any other project, and the future shared component architecture is decided separately.
- Unchanged in this change: `verify` has no new check; the tools under `.plugins/plugin-manager/tools/` and `.plugins/plugin-manager/make.mk` are untouched; marketplace, manifest and documentation functions are unchanged; `plugin.json` has no new field.
- The fixed catalogue texts of the Plugin Manager keep their stored operator language and informal German address (see the accepted deviation below).
- Two observations about the Coding Agent tooling, passed on without any change there: (1) its review helper refuses input paths with dot folders (for example `skills/setup/templates/sync/.plugins/...`) although the process description allows `skills/setup/templates/`; (2) saving an assessment changes the task revision without any change of the task text.

## Verification evidence

Structure of the evidence and the commands that produce it:

- `make sync-templates` writes the derived copies.
- `make test`, `make verify`, `make check` and `make quality` are the local deterministic checks.
- The AC11 comparison of the existing catalogue entries (`skills/_shared/messages/plugin/{de,en}.json`, `skills/_plugins/plugin-manager/ensure/texts/{de,en}.json`) with the frozen snapshot is the contract test `tests/contracts/test_catalogue_snapshot.py`. Its differences are printed with `python3 -B -m tests.contracts.test_catalogue_snapshot`. Allowed: the change of `questions.intro_files.question` in both plugin catalogues, no change in the texts of `ensure`, and entries that were only added. The test and the snapshot were temporary: after the acceptance they were removed (`tests/fixtures/catalogue_snapshot/` and `tests/contracts/test_catalogue_snapshot.py`), after their result had been recorded below.

Results of the final local run (2026-12-17, working tree, nothing committed; run by the lead after the last change):

- `make sync-templates`: ran, the working tree was unchanged by a second run.
- `make test`: 502 tests, OK. The baseline before the first change was 376 tests, OK.
- `make verify`, `make check`, `make quality` (ruff check and format check): exit 0 each.
- AC11 comparison (`python3 -B -m tests.contracts.test_catalogue_snapshot`): the plugin catalogues (de, en) differ from the snapshot in exactly one entry, `questions.intro_files.question`, which no longer names the modules and says that only `.plugins/plugin-manager/rules` is maintained; no entry was removed and no other entry changed. The `ensure` texts (de, en) have no changed entry; added entries are `failures.ENSURE_MODULE_UNAVAILABLE.cause` and `.fix` in both languages.
- Independent final review (fresh reviewer, read-only): no evidenced defect found for AC1 to AC15; it re-ran `make test` (502 tests, OK). Not checked by it: the scope files, the outdated documentation pages and the rest of the existing `ensure` tests beyond the diff. Optional notes: `str.splitlines()` also splits on form feed and similar characters, which could shift the fifth line of the version check (practically irrelevant); the static AC1 check for `existing.md` proves that the sentences exist, not that a model asks no module question (see the limitation below).
- Not run: `make test-behavior` and any model or host dialogue test.

Final state after the acceptance (2026-12-17; the operator accepted the task, the knowledge files of `delivery`, `shared-modules` and `skills` were updated, the temporary snapshot and its test were removed; nothing is committed):

- `make sync-templates`, `make test` (500 tests, OK; the two tests of the removed snapshot test are gone, the 502 above included them), `make verify`, `make check` and `make quality`: exit 0 each, run on this final state by the executor.
- The writes of the three scope files and of `index.json` through the knowledge helper passed its structure check for scopes; `scope_rev` of the three targets was updated.
- Manual acceptance by the operator: `style.md` equals the approved standard byte for byte, the module rule split was read and accepted, `AGENTS.md` was read and accepted. The limited discoverability of the migration command is accepted as known potential for improvement.
- Not run: `make test-behavior` and any model or host dialogue test.

## Known limitations and accepted deviations

- The agent-steering texts (the standard, the Read-first lines, the changed flows and the reworded rules) are verified only by static structure checks and deterministic tests, not by a model or host dialogue test. Such a test remains possible on a separate approval.
- Accepted deviation: the fixed catalogue texts of the Plugin Manager keep their stored operator language and their informal German address and do not adapt to an explicit wish for another address. This deviates from the communication standard on purpose; reworking the catalogue system is not part of this change.
- The outdated documentation pages under `.plugins/plugin-manager/docs` were not changed.
- The statement in `AGENTS.md` of the Plugin Manager repository is verified at acceptance by reading it; there is deliberately no wording or partial-sentence test on `AGENTS.md` (operator decision).
- The fixed menu question `skill_task` has no entry for the new `standard` command (it is reached only with a request), and the frontmatter description of `skills/skill/SKILL.md` was not extended.
- No model tests were run; `make test-behavior` was not approved.

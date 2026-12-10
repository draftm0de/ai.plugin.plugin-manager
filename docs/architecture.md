# Repository architecture / Repository-Struktur

- `AGENTS.md`: common agent rules, managed by the Manager in plugin repositories; `CUSTOM.AGENTS.md`: the plugin's own instructions.
- `SCOPE.md`: confirmed goals, non-goals and acceptance criteria; draft until agreed.
- `skills/<name>/SKILL.md`: public skill entry points for plugins.
- `skills/<name>/scripts/`: distributed runtime; no imports from a developer checkout.
- `skills/setup/scripts/`: the setup state helper, entry `setup_state.py` and package `state/` (public API in `state/__init__.py`); `prerequisites.py` is the write-free Git check at the start of setup, apart from the state helper, which runs no Git.
- Every writing operation of the state helper notes what it changed (`state/journal.py`) and takes it back in reverse order when a later write fails. What it notes is the content the write replaced and the content it was meant to leave, never a second read of the file: a write of others in between cannot pass for the own one. The rollback touches a path only while it still holds the intended content (a created folder: while it is empty); a path that others changed after the own write is left alone, and so is a file whose written content differs from the intended one. Then, and whenever a change cannot be taken back, the message says that it is not known whether anything changed.
- `skills/_shared/`: optional shared runtime/rules, no extra SKILL.md.
- `scripts/`: development, validation and distribution helpers only.
- `tests/unit/`, `tests/integration/`, `tests/contracts/`: deterministic tests.
- `tests/behavior/`: explicit model tests, host runs included; `tests/native/`: explicit tests with real external tools, without a model.
- `tests/fixtures/`, `tests/support/`: fictional data and shared helpers.
- `docs/standards/`: coding, message, test, skill and document standards, managed by the Manager and identical in every plugin (plugin repositories only; edited only in `skills/_shared/templates/plugin/sync/docs/standards/`).
- `docs/`: maintained documentation. Do not duplicate authoritative product facts.
- `.project/plugins/plugin-manager/local.json`: ignored machine-local path of the marketplace checkout, never committed.

Plugin repositories have plugin.json and derived host manifests, never marketplace
catalogs. Marketplace repositories have marketplace.json and derived host catalogs,
never new embedded plugins. GitHub repository creation is outside these tools.

The rules for the context and for failures are those of `docs/standards/coding.md` ("Context instead of globals", "Failures")
and `docs/standards/messages.md`. How this plugin meets them:
- The one explicit context is `runtime_context.py`, with its single resolver, in `skills/_shared/scripts/` (shared code that
  imports nothing from `setup`). It holds the data root, the Manager root, the message texts and the plugin name; the entry
  file puts its scripts folders on the import path and the scripts import each other by name. `Locations`, `MessageContext`
  and the setup `Context` are replaced by it.
- The entry files read `__file__` once and pass their location to the resolver: `setup_state.py`, `prerequisites.py`,
  `modify.py`, `skill.py`, `workflows.py`, `documentation.py`, `plugin_audit.py`, `standards_check.py`, `operator_language.py`,
  `messages_base.py` and the command-line entries below
  `skills/_shared/scripts/verify/` (`structure.py`, `standards.py`, `docs.py`, `conventions.py`, `hashes.py`).
  A contract test checks this.
- What only `setup` needs (the kinds, template base and skeleton, `lock_path`) is a layer that `setup` builds on top of the
  shared context in `skills/setup/scripts/state/context.py`.
- Every entry file starts its work through `messages_base.run` (R26, R30); there is no per-script error mapping, no
  `parser.error` text and no JSON `ok: false`/`message` answer for a failed state helper operation.
- The answers of `status`, `gate` and `questions` are results (JSON); a check that finds problems (`plugin_audit verify`,
  `standards_check`) answers with its result and exit 1; the findings of `documentation.py validate` are warnings and it
  answers with exit 0 (R37, R53).
- `run` reads `--message-language` (not `--language`, which `setup_state.py setup` uses for the operator language), falls
  back to the saved operator language and takes what was already changed as a fact. It is part of the managed
  `messages_base.py`, whose source is `skills/_shared/templates/plugin/sync/`.
- `messages.md` and `gate.md` under `skills/_shared/` name `messages_base.py --skill <skill>` for host failures.

Root scripts are not shipped runtime. Keep runtime dependencies inside the plugin
payload. Do not store user state in the installed plugin. Use only needed directories.
Before claiming completion, compare implementation against each confirmed requirement
and distinguish missing evidence from verified contradictions. Files existing and
structural checks passing do not prove domain behavior or host acceptance.

Die Struktur ist eine Entwicklungsregel, keine Garantie für LLM-Verhalten. Das
bestätigte Zielbild bleibt maßgeblich. Fehlende Belege und tatsächliche Widersprüche
getrennt berichten; fachliche Erfüllung braucht Source-Review und passende Tests.

## Solution of requirements

How the requirements of `SCOPE.md` are met. A requirement states what is observable; this section states how.

### R12: Setup dispatch and synchronization

- The skeleton is the sync list of the configured kind (R16) with parent folders, the ignore rule and the skeleton evidence; it needs no `plugin.json` or marketplace and invents no identity.
- The Git check is write-free and the same for both kinds. Its stop message names only the missing commands, with the folder name as the suggested repository name, in the language passed with `--message-language`, else the saved operator language, else English (the entry flow passes no language).
- A folder without `plugin.json` is accepted when it holds only `.git` and `.idea` (checked as directories, never opened), a regular UTF-8 `.gitignore`, valid `.project` metadata and the managed `CLAUDE.md`; any other skeleton path is other content and stops the setup.
- The lock holds per managed file the pair `source_hash` and `local_hash`. Classification: missing locally, copy from a valid source and record both hashes after verification; source and local identical, correct a missing or stale pair without a dialogue; contents differ and the stored pair equals the current pair, the deviation is accepted without dialogue or writes; an exact copy at the last sync, untouched since, whose source changed, is updated and named by path; every other case with differing contents needs a decision (also with no pair or no lock).
- Status reports path, hashes, reason and the decision needed, and asks nothing. "Keep local file" leaves the local bytes and records both current hashes; "adopt template" replaces only the selected file (mode kept), verifies it and records both hashes. A decision holds only for the shown pair; a changed pair stops for a new check.
- Removal applies to a single missing source of a listed path while the template base exists and holds at least one managed source; a missing or invalid base, symlinks, wrong types and read errors are technical conflicts, never removal. A file is deleted automatically only if the lock proves ownership and the current local hash equals the stored `local_hash` and the stored `source_hash`. Without lock evidence nothing is deleted; a locally missing owned file only loses its lock entry. "Keep" records `source_hash` null with the current `local_hash` (a documented extension of lock `schema_version` 2, set only by this decision), so an unchanged repetition does not ask again and a later local change does; a returning source is classified normally.
- After a removal only empty parent folders of the removed file go, bottom-up with `rmdir`; never needed skeleton folders, the project root, `.git`, `.idea` or `.project`.
- Status reports automatic removals, questions, kept files, unowned files and lock cleanup separately; the skeleton flow executes the automatic part. Folders are not hashed or moved; a new managed file needs an entry in the fixed list; a removed source stays recognizable only while its path remains in that list. Accepted deviations cause no sync routing and never mean `matches_template`.
- Configuration runs through the existing `create --kind plugin` generator; how it treats managed files is R17. Read-only requests run one status only. Dialogue and flow text is instruction evidence, not model or host behavior.

### R15: Configuration evidence

- The helper reads the plugin name from `plugin.json` (it has no option for it). The format is `{schema_version: 2, plugin, kind, artifact, configured_at, marketplace}`: `kind` is plugin or marketplace (the kinds of the manifests); `artifact` is the name of the created plugin or marketplace; `configured_at` is an ISO-8601 UTC timestamp; `marketplace` is `{name}` (the name is the identity of a marketplace, which has no repository of its own) for a kind whose manifest says `requires_marketplace`, and null for every other kind. `schema_version` 1 is unsupported.
- Status reports `configuration {plugin, configured, kind}`.
- The operation `record` writes the file only after a passed configuration run (generator checks passed) and, for a kind with `requires_marketplace`, only if `local.json` names a marketplace checkout whose `marketplace.json` lists the plugin (name and the plugin's repository URL). It takes the identity `{name}` from that checkout and otherwise refuses with `not_associated` (its message asks to fix the assignment at the marketplace, because `associate` itself needs this evidence) without writing.

### R16: Skeleton templates, lock and manifests

- The folder a file lies in is the only statement of its class (R16): the folders and the generated hash file are the lists.
- Templates lie in `skills/_shared/templates/<kind>/sync/<project path>` (copied 1:1, recorded in the lock, synchronized under R12) and `skills/_shared/templates/<kind>/seed/<project path>` (created once when missing, with a short intro of what the file is for, never what it does; never hashed or synced). The folders and the generated hash file are the lists.
- The lock is `.project/plugins/<plugin>/skeleton.json` and records per verified path `{source_hash, local_hash}` as full SHA-256; `schema_version` 2 is the only supported format.
- `skills/_shared/manifests/<kind>.json` is only `{schema_version: 1, product, requires_marketplace, derived: [{path, generate, check}]}`: `product` is the root file naming the kind or null; `requires_marketplace` is a boolean, true only for the kind plugin; `derived` are catalogs produced by a named command of the kind and only verified by its check command, never copied or hashed. The marketplace has `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json` (`marketplace.py sync` / `check`).
- `skills/_shared/manifests/<kind>.sync.json` is generated, never edited by hand: `{schema_version: 1, files: {<path>: {sha256, executable}}, removed: [<path>]}`, sorted, with a trailing newline. `files` lists exactly the files of `sync/`; `removed` lists tombstones and may not overlap `files`.
- `scripts/build_hashes.py` (`make build-skeleton-hashes`, which keeps `removed`) writes the file; `scripts/verify/hashes.py` verifies it (exit 1 naming each path on a hash or executable mismatch, a missing or unlisted file, an invalid file or an overlap) and runs in CI as part of verify (R47).
- Which entries of `sync/` are template files is one rule, `counts` in `scripts/verify/hashes.py` (everything but a compiled-code cache, an empty file included); the helper loads it from there, so `setup` and `verify` judge the folder alike.
- The helper trusts the file only as the expected value: before copying or comparing it hashes every source of `sync/` and refuses with a `template_base` conflict (the reason names `make build-skeleton-hashes`) and writes nothing.
- Removal rules of R12 apply only to paths in `removed`. Templates and manifests carry `-text` in `.gitattributes` so line endings never change a hash. The icon a seed brings is a neutral placeholder.
- Ignore rules: `/.project/operator.json` is written for new plugin repositories and added by `setup` to every repository it configures (R11), together in one `.gitignore` write; setup accepts `plugins` next to `operator.json` as an entry of `.project` in a fresh folder; `/.project/plugins/*/local.json` is written in every plugin repository where the association is written, its effectiveness checked with Git before writing; the marketplace side keeps `.local/`.
- The explicit change of a saved operator language (R9) is `setup_state.py change-language --language <tag>`, run by `skills/setup/flows/change-language.md` only on the person's request. It needs a saved preference, writes only `.project/operator.json` of the selected project (through `operator_language.py`, rolled back on failure), writes nothing for an identical language and answers with a `result_message` from the section `language_change` in the language that was set. `language --language` and `setup --language` never replace a saved language (`language_differs`).

### R20: Marketplace creation call

The marketplace setup is the flow `skills/setup/flows/marketplace.md`; there is no skill `skills/marketplace-create`. The Manager has no `commands/` folder: Claude Code offers every skill as `/plugin-manager:<skill>` itself. `flows/configure.md` asks "Plugin or marketplace?" first (R17), holds the dialogue rules shared by both kinds (section "Guided dialogue (both kinds)") and hands over to the marketplace flow. The synced files of a marketplace are listed in `manifests/marketplace.sync.json`.

The call is `workflows.py create --kind marketplace --root <folder> --name ... --display-name ... --owner ...`; success is exit 0 (the answer carries `action`, `changed` and `published: false`, but no `ok` or `checks`). Then `record --kind marketplace --artifact <name>` writes the configuration evidence, then status leads to the skeleton flow (hash evidence) and ready.

### R21: Association

- `config.json` carries the identity `{name}`; the ignored `.project/plugins/plugin-manager/local.json` is `{schema_version: 1, marketplace_path}` (strict). A plugin-side `.local/marketplace.json` is neither written nor read; the marketplace side keeps the checkouts of its plugins under `sources` in its own `.local/marketplace.json`.
- The flow is `skills/setup/flows/associate.md`; the operation is `workflows.py associate --root <plugin> --marketplace <local path> [--drop-missing-old]`; the name of the running plugin comes from the context, never from an option or a constant. The setup skill routes a request to set, change or move the marketplace to it after the language gate.
- `associate` requires configuration evidence (schema 2) of a kind with `requires_marketplace` and a `plugin.json` whose name equals the artifact. It validates the target structurally as a marketplace (a `marketplace.json` with a name at its root, no `plugin.json`, valid catalogs; no configuration evidence of the target is required). Neither `.local` of the marketplace nor `local.json` of the plugin may be tracked, and the ignore rules must be effective.
- The same marketplace is idempotent. The same checkout under a new name (the path in `local.json` leads to this checkout, which lists the plugin) is an identity update: only the identity in `config.json` changes.
- A change to another marketplace is ONE rollback-capable transaction: entry and sources of the plugin in the new marketplace; removal of exactly this plugin's entry (matching name and repository URL) and of its `sources` mapping from the old marketplace; both host catalogs of both marketplaces regenerated; identity in `config.json` and path in `local.json`; a `marketplace_url` recorded in `docs/documentation.json` is replaced by the `origin` of the new checkout, or removed when it has none, so that `docs` states it as open (R35). The old marketplace is found through `local.json` and must carry the name of the identity. If it is not available, the change is refused unless `--drop-missing-old` is given, which releases only the local reference and the identity and reports `old_catalog_entry_remains: true`.
- The first association happens through plugin creation, which validates the marketplace like `associate` before any write, then writes `local.json`, and refuses an existing association to another marketplace ("use associate to change").
- `associate` creates no development tools. Its answer has `action`, `changed`, `from`, `to`, `published: false`, `old_catalog_entry_remains`, `old_catalog_entry` (marketplace and plugin of the entry that is left) and a note that the changed files (`config.json`, on a change the `docs/documentation.json` of the plugin, `marketplace.json` and host catalogs of the marketplaces involved) are committed files left unversioned.
- `setup_state.py status` reports `association {marketplace, path, state: ok|path_missing|path_invalid|mismatch|unsupported}` for a kind with `requires_marketplace`. The read-only verification reads the path only from `local.json`; its messages name the plugin-manager association.

### R22: Generator operations

The command line is `skills/_shared/scripts/workflows.py`; the Python operations are `create_marketplace`, `create_plugin` and `associate`. Arguments of the other kind that `create` rejects before any write: for kind marketplace `--marketplace`, `--repository`, `--skeleton`, `--description`, `--author`, `--languages`, `--default-language`, `--license`, `--license-file`, `--copyright-year` and `--copyright-holder`; for kind plugin `--owner`, and `--marketplace` is required.

### R23: Skill dispatch

- `verify` detects the kind with `--kind auto`; only the check scripts `structure.py`, `standards.py` and `standards_check.py` accept an explicit `--kind`, as a development option.
- `docs` has no gate: it runs on any repository. The stop message of `modify` is delivered by `gate` as `message` and written unchanged. Its layout is R25: "The <action> action was stopped, because this folder is not set up yet, or only partly (<plain reason>). Nothing was changed.", a blank line, "Please run `/plugin-manager:setup` first. Then call /plugin-manager:<action> again." with both call forms. Its language is that of R26.
- The question after the stop message has two answers (run `/plugin-manager:setup` now: yes or no).

### R24: Modify

- The helper takes `--name`, `--display-name` and `--description`. The display name of a plugin is `extensions.com.openai.interface.displayName` of `plugin.json`; on a rename `artifact` in `config.json` follows.
- The catalog entry of the plugin is updated in the same rollback-capable transaction when the checkout named by the ignored `local.json` is available (R21); otherwise the answer carries `catalog_entry_remains: true` with the values to change there.
- For a marketplace the affected plugins, listed only on a change of the name, are the checkouts listed in its ignored `.local/marketplace.json` (name, path). A plugin repository takes a new marketplace name through `associate` (identity update, R21).
- The answer has `action: "modify"`, the kind, `changed`, `from`, `to`, `published: false`, `catalog_entry_remains` and `affected_plugins`; call forms are `/<name>:<skill>` and `<name>@<marketplace>`.

### R62: Skill

- `skills/skill/scripts/skill.py` has `list`, `add` and `describe` (`describe --dry-run` answers with the write question). It has no gate: it checks the folder itself, and writes through `apply` of `workflows.py`, so a failed write is rolled back.
- The new files come from `skills/skill/templates/`; `references.json` names per section the files of the target a new skill may refer to, and a line is used only when its file exists.
- `list` answers with name and description only, so that the model reads no skill file.

### R26: Failures

- Every command of R26 starts through the command frame `run` of `messages_base.py`. These are the entry files of the skills and shared scripts, the check scripts of `scripts/verify/`, `scripts/plugin.py` of a plugin, `scripts/marketplace.py` and `scripts/local_plugins.py` of a marketplace, `scripts/run_tests.py`, `tests/behavior/run_cases.py` and `operator_language.py`. `tests/behavior/model_call.py` is no entry file but a building block that the model test runners import; it has no command frame of its own, and a failure of the model call reaches the person through the frame of the runner that started it.
- The closed gate is an answer of the state helper. A conflict of `status` holds its technical detail only in the field `reason`, which the question `technical_details` shows on request.

### R30: Shared message module

- `skills/_shared/scripts/messages_base.py` and `skills/_shared/messages/base/de.json` and `en.json` are managed files; their source is `skills/_shared/templates/plugin/sync/`, as is that of `operator_language.py`.
- `messages_base.py` holds the failure class `Failure`, the texts as an explicit context (`Texts`; the folder is required), the language choice, the reader of the plugin name from `plugin.json` and the command frame `run`. `run` takes the texts as a required parameter, parses the call and turns a bad call into `ARGS_INVALID`.
- `operator_language.py` raises failures with codes of the base texts.

### R45: Taking a kept file back

`setup` calls `sync --decision adopt` of the state helper for exactly the named pair; it records both current hashes and shows no content.

### R50: Texts of the write question

Both texts are built in the helper, German and English. The helper's own evidence file (the lock) is bookkeeping and is not part of the question or the list. The generators `create` and `associate` answer the question when called with `--plan` and write nothing then; the flow calls them again without it only after an explicit yes. Helper commands are run as plain single commands. A generator writes a created file with the machine's usual mode (`0o666` minus the umask) and keeps the mode of a changed file.

### R51: Retired check scripts

- The former `scripts/verify.py` and `scripts/docs_rules.py` are listed as removed in the hash files, so the removal rules of R16 delete untouched copies and keep changed ones for a decision.

### R63: Prerequisites of a skill

- `ensure.py` reads `skills/_shared/templates/{seed,sync,section}` and `skills/<skill>/templates/{seed,sync,section}`. Everything else below these template folders, such as the skeletons of `plugin/` and `marketplace/`, is not its concern.
- Contents are compared directly; there are no hash files and no lock. The section is delimited by `<!-- plugin:<name> -->` and `<!-- /plugin:<name> -->`. `{plugin}` is replaced in `seed` and `section` only, so that synced code stays as it is.
- It depends only on `messages_base.py`, `runtime_context.py` and the message codes `ENSURE_*`, so that a plugin can carry a copy; it therefore has its own small writer instead of using `workflows.py`.
- `setup` calls it only for a plugin the Manager never configured (`flows/existing.md`); the old configuration, skeleton and sync flows stay for every other folder until they are replaced. The templates of the Manager are `skills/_shared/templates/seed/{AGENTS.md,CLAUDE.md,assets/icon.png}` and `section/AGENTS.md`.
- It is not in a sync list yet.

### R35: Where a plugin names its marketplace

`plugin.json` is closed at its top level by its format, so the entry stands below `extensions` as `io.draftmode.marketplace` `{name, url}` (`documentation.py`). It wins over the configuration evidence and `marketplace_url`, which only `setup` and `associate` still write. `docs --marketplace <folder>` writes it in the same rollback-capable run as the pages.

## A new plugin or marketplace (R64)

`skills/setup/scripts/create.py` writes the few files of a new repository in one transaction, the entry in the named marketplace included. It reuses the writer of `workflows.py`, the manifest derivation of the plugin template and the skill template of `skill`. It records no configuration evidence, so a later `setup` treats the result like any repository it never configured. The former generator stays only for repositories configured earlier.

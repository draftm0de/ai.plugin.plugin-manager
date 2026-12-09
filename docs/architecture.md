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
- `.project/review/`: ignored stored review reports of the reviewed repository (R65), never committed.

Plugin repositories have plugin.json and derived host manifests, never marketplace
catalogs. Marketplace repositories have marketplace.json and derived host catalogs,
never new embedded plugins. GitHub repository creation is outside these tools.

Runtime scripts take no location or state from module globals or `__file__`. What a script reads from
the parent (manifests, templates, message texts), the root of the running Manager and the name of the
running plugin come in as ONE explicit context (`runtime_context.py`) with no default value anywhere:
- The context and its single resolver live in `skills/_shared/scripts/` (the resolver is shared code and
  imports nothing from `setup`). It holds the data root, the Manager root, the message texts and
  the plugin name, and no location of shared scripts: the entry file puts its scripts folders on the import path (the
  one place that reads `__file__`) and the scripts import each other by name; `Locations`, `MessageContext` and the setup `Context` are replaced by it.
- Only the entry files read `__file__`, once, and pass their location to the resolver: `setup_state.py`,
  `prerequisites.py`, `modify.py`, `workflows.py`, `documentation.py`, `plugin_audit.py`, `standards_check.py`,
  `operator_language.py`, `review_report.py`, `review_delta.py`, `messages_base.py`, `verify/__init__.py` and the command-line entries below `skills/_shared/scripts/verify/`
  (`structure.py`, `standards.py`, `docs.py`, `conventions.py`, `hashes.py`, `scope.py`).
- What only `setup` needs (the kinds, template base and skeleton, `lock_path`) is a layer that `setup` builds
  on top of the shared context in `skills/setup/scripts/state/context.py`.
- `messages_base.py` takes the texts folder and plugin name as required parameters.
- Shared scripts are code, never part of the context, and the shipped command line has no option for it.
  Code callers, tests included, pass their own data. A contract test checks the `__file__` rule.

Failures have one path (R26, R30): every entry file starts its work through `messages_base.run`, and code below it raises
`Failure` with a message code and facts. Nothing prints a failure itself: there is no per-script error mapping, no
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
- Ignore rules: `/.project/operator.json` and `/.project/review/` are written for new plugin repositories and added by `setup` to every repository it configures (R11), together in one `.gitignore` write; setup accepts `review` next to `operator.json` and `plugins` as an entry of `.project` in a fresh folder; `/.project/plugins/*/local.json` is written in every plugin repository where the association is written, its effectiveness checked with Git before writing; the marketplace side keeps `.local/`.
- The explicit change of a saved operator language (R9) is `setup_state.py change-language --language <tag>`, run by `skills/setup/flows/change-language.md` only on the person's request. It needs a saved preference, writes only `.project/operator.json` of the selected project (through `operator_language.py`, rolled back on failure), writes nothing for an identical language and answers with a `result_message` from the section `language_change` in the language that was set. `language --language` and `setup --language` never replace a saved language (`language_differs`).

### R20: Marketplace creation call

The marketplace setup is the flow `skills/setup/flows/marketplace.md`; there is no skill `skills/marketplace-create` and no `commands/marketplace-create.md`. `flows/configure.md` asks "Plugin or marketplace?" first (R17), holds the dialogue rules shared by both kinds (section "Guided dialogue (both kinds)") and hands over to the marketplace flow. The synced files of a marketplace are listed in `manifests/marketplace.sync.json`.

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

- `verify` and `review` detect the kind with `--kind auto`; only the check scripts `structure.py`, `standards.py` and `standards_check.py` accept an explicit `--kind`, as a development option.
- The stop message of `docs` and `modify` is delivered by `gate` as `message` and written unchanged. Its layout is R25: "The <action> action was stopped, because this folder is not set up yet, or only partly (<plain reason>). Nothing was changed.", a blank line, "Please run `/plugin-manager:setup` first. Then call /plugin-manager:<action> again." with both call forms. Its language is that of R26.
- The question after the stop message has two answers (run `/plugin-manager:setup` now: yes or no).

### R24: Modify

- The helper takes `--name`, `--display-name` and `--description`. The display name of a plugin is `extensions.com.openai.interface.displayName` of `plugin.json`; on a rename `artifact` in `config.json` follows.
- The catalog entry of the plugin is updated in the same rollback-capable transaction when the checkout named by the ignored `local.json` is available (R21); otherwise the answer carries `catalog_entry_remains: true` with the values to change there.
- For a marketplace the affected plugins, listed only on a change of the name, are the checkouts listed in its ignored `.local/marketplace.json` (name, path). A plugin repository takes a new marketplace name through `associate` (identity update, R21).
- The answer has `action: "modify"`, the kind, `changed`, `from`, `to`, `published: false`, `catalog_entry_remains` and `affected_plugins`; call forms are `/<name>:<skill>` and `<name>@<marketplace>`.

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

### R60, R62 to R65: Evidence, report, check, resolution and stored report of the review

The evidence helper (R60) lists all public skill texts, documentation pages, sources and tests and, as `other`, every further public file except `SCOPE.md` (message texts, templates, manifests, root configuration); private and ignored files stay excluded.

The independent check solves R63; the stored report and the carrying over of findings solve R65.
- `skills/_shared/scripts/review_report.py` (entry file, command frame `messages_base.run`) has the operations `save`, `show`, `set-status`, `refuted`, `carried` and `render`. It writes only into `<target>/.project/review/`, and only where `.gitignore` holds the exact line `/.project/review/`; it refuses a link on the way and checks the whole draft before the first write. Its failures carry the codes `review_*` in both languages; the words of the Markdown view stand in the section `review_report` of `plugin/<language>.json`.
- One run is one call of `/plugin-manager:review`: the fixed question `review_cost` once at the start (one helper agent per group, or sequence), the comparison group after group, the blind check of every finding, then the save, then the resolution. There is no separate call for the check.
- The check gives a checker, per group, only the cited places (file and line, read at that time) and the text of the requirement or standard; title, observation, proposal and conclusion stay with the comparison. Its result per finding is `verdict` confirmed, refuted or unclear with a reason. The draft handed to `save` carries `verdict` and `reason`; the report shown holds only confirmed and unclear findings and the number of refuted ones.
- One report is one file `<UTC time>.json`, written atomically; a file with another name in the folder is foreign and untouched. The format is `{schema_version: 2, created_at, commit, mode, base, full_base, delta, escalation, completeness: {checked, total, unchecked}, groups: [{id, title}], findings, not_read}`; only version 2 is read, a report of another format (version 1 included) is refused with its path and never read, migrated or overwritten (R66). A hook reads this file directly, because a plugin does not receive `review_report.py`; the fields it may rely on are those of R66 below. A finding is `{id, group, size, requirements, title, expected, observed, evidence: [{path, line, sha256}], proposal, test, class, managed, status, verdict, reason, updated_at}`. The number `id` is `<group>.<n>`, fixed over all reports of the folder (see below). `class` is clear, open or test; `managed` marks files the review may only name.
- Saving sets the status from the verdict: confirmed gives `confirmed`, refuted gives `refuted` (reason required), unclear gives `open` (reason required), no verdict gives `open`. The hash of each cited file is taken at saving; `show`, `refuted` and `carried` report `stale` when a cited file now differs or is gone.
- A number belongs to one finding in all reports of the folder. The state of a number is its entry in the newest report that holds it. "The same finding" means the same number and the same title (compared without case and white space); a draft that gives a stored number to a finding with another title is refused with `review_finding_number_taken`, before any write. A finding listed again under its number keeps its stored status: without a verdict it stays as stored; a verdict of the draft judges it anew only when it is open, confirmed or refuted with a `stale` cited file; a `decided`, `fixed` or unchanged `refuted` finding keeps status, verdict, reason and time whatever the draft says, and a decided or fixed one stays so even when its files changed (a new problem is a new finding with a new number and title). Reworded titles therefore count as a new finding: a review that lists a finding again copies number and title from `carried`.
- Later status changes (`set-status`): `open` to `open` (unclear, reason required), `confirmed`, `refuted` or `decided` (reasons required for the last two); `confirmed` to `fixed` or `decided`; `refuted`, `fixed` and `decided` are final.
- A later run asks `refuted` and `carried` before it reports; both read every stored report and use the newest state per number. A refuted finding with `stale: false` is left out; an open or confirmed finding of any report with `stale: false` is listed again (and checked again); a stale one is examined anew; a fixed or decided one is not listed. `carried` also returns `used`, every number ever stored with title, status and `stale`, from which a new finding takes a free number and which keeps decided, fixed and refuted findings from being reported as new. `show` and `render` stay per report (the newest by default). `set-status` without `--report` changes the newest report that holds the finding; the newest state per number is the one read afterwards.

### R66: Check of the changes

`skills/_shared/scripts/review_delta.py` (entry file, command frame `messages_base.run`, context from `runtime_context.resolve`) derives the set of a check of the changes from Git. It reads only: Git, the files of the reviewed repository, the stored reports through `review_report.py` and the lock of the synced files; it writes nothing and runs no code of the target. It is not part of the synced `scope.py`, whose four copies stay unchanged, so that no resync reaches a repository. The call is `review_delta.py delta --target <repository> [--full]`; `--full` is how the skill passes the person's words "check everything", and no argument of the call itself selects it (R23, R55).

- **Base state.** The newest stored report holds `commit`, `mode`, `base` and `full_base`. The base state is its `commit` when the commit and `full_base` are available (`git cat-file -e <commit>^{commit}`); the uncommitted state is `git diff --name-status -M -z <commit>` against the working tree plus `git ls-files --others --exclude-standard`, the same Git view of public files as the evidence helper. `.git`, `.project`, `.idea` and `__pycache__` are left out. `head` is `git rev-parse HEAD`; the skill takes it unchanged as `commit` of the draft.
- **The changed set.** The changed files (a rename counts as both paths), plus the files cited by a stale finding (R65). The requirements are those whose `Source:` or `Test:` lines name one of these files, in the working tree or in `SCOPE.md` at the base state, those whose section is new, removed or changed (compared by the hash of the section text), and those of stale findings. A changed file that no requirement names, except `SCOPE.md`, is `standards_only`. `hashes` holds the SHA-256 of every file of the set that exists.
- **Full check.** `escalation` lists the mechanical reasons: `full_requested`, `no_git`, `no_report`, `base_missing` (the newest report names no commit or no full base), `base_unreachable`, `standards_changed` (a file below `docs/standards/`), `agents_changed` (`AGENTS.md`), `managed_changed` (a path the lock records or a file below a `templates/*/sync/` folder) and `review_rules_changed` (the files of the review itself and, compared as data against the base, the section `review_report` and the failures `review_*` of the message files). The words of the codes stand in both languages in `review_report` of the message files. The skill never asks first: the report names the reason.
- **Answer.** JSON with `mode` (`delta` or `full`), `head`, `base`, `full_base` (the head for a full check), `delta` (`files`, `requirements`, `standards_only`, `hashes`; null for a full check) and `escalation`.
- **Stored report, version 2.** The draft carries these parts unchanged; `check_draft` refuses a draft in which a full report has a base or a delta or a full base other than its commit, or in which a report of the changes lacks base, full base, commit or one of the four lists, names a reason for a full check, or has a hash that is not a SHA-256. `completeness.total` of a report of the changes counts the requirements of `delta.requirements`. `check_draft` refuses a draft in which `unchecked` does not name exactly `total - checked` requirements or in which the total of a report of the changes differs from that count (`review_report_incomplete`). It does not recompute the set against `review_delta.py`: the set depends on the moment of the derivation, and the skill takes it over unchanged as a rule of its instructions. `load` reads only version 2 with a `mode`; every other file is refused with its path (`review_report_unsupported`), and `save`, `show`, `carried` and `refuted` stop with it, so that the person moves the old file away once. `render` shows the mode, the base state and the counts with words of `review_report`, never says "complete" for a check of the changes and shows no refuted finding but their number.
- **Fields a hook may rely on** (read directly from `.project/review/<UTC time>.json`): `schema_version`, `commit`, `mode`, `base`, `full_base`, `completeness`, `delta.files`, `delta.requirements`, `delta.standards_only`, `delta.hashes`, `escalation`, and per finding `id`, `status`, `evidence[].path` and `evidence[].sha256`. `stale` is not stored: it is the comparison of a cited file's hash with `evidence[].sha256` at read time.
- **Chains.** A check of the changes continues a full check (`full_base`); there is no fixed limit on a chain, the report names the full check it rests on.

### R67: Gate of the pre-push hook

`githooks/pre-push` (sh, managed, executable) only calls `scripts/push_gate.py --remote="$1"` and passes on the lines Git gives it on stdin. `scripts/push_gate.py` is a managed file of the plugin templates (the Manager's own copy equals it); a marketplace has neither. The context (root, texts, plugin name) is resolved from the location of the entry file, the command frame is `messages_base.run` with the skill name `push` and no plugin, so that a message ends with its own "push again" sentence (`after`) instead of a call form. The language is `--message-language`, else the saved operator language, else English. The wording stands in the base texts: the failures `PUSH_REVIEW_MISSING`, `PUSH_REVIEW_NOT_COVERING`, `PUSH_FINDING_CONFIRMED`, `PUSH_CHECKS_FAILED`, `PUSH_REPORT_UNSUPPORTED`, `PUSH_EXPORT_ATTRIBUTES`, `PUSH_GIT_FAILED` and `PUSH_INPUT_INVALID` and the section `notices` (`push_open`) for the open findings; all other messages are the shared ones. Their fixes name the skills of the Manager, because a plugin has neither the review nor its helper.

- **Range.** Per ref the pushed commit is the commit its local object leads to; a deletion is skipped. The new commits are `remote..local`, or, for a new branch or a remote state this clone does not have, `local --not --remotes=<remote>`. Without a new commit the ref passes. The pushed files are those that `git log -m --name-only --no-renames` lists for the range.
- **Export.** `git archive` of the pushed commit is written below a temporary folder outside the repository (plain files and folders only, no link, no path that leaves the folder). Before the export, every `.gitattributes` of the pushed commit (found with `git ls-tree -r`, read with `git show`) and `info/attributes` of the clone is scanned for the attributes `export-ignore` and `export-subst` (any pattern, any form, every token after the pattern); the first file that has one stops the push with `PUSH_EXPORT_ATTRIBUTES` and its path. This text scan was chosen over comparing the file list of the export with `git ls-tree -r`, because that comparison would miss `export-subst`, which changes content and not the list; the scan may stop a push for a rule that matches nothing, which is the safe side. The folder is removed at the end.
- **Checks.** The five check scripts of this checkout run with `--source <export>`, then `scripts/plugin.py check` of the export itself, because that script has no source option; the first that does not pass stops with `PUSH_CHECKS_FAILED`. No tests and no model run.
- **Reports.** The stored reports are read directly from `.project/review/` (a plugin has no `review_report.py`) with the fields of R66; a file of another format stops with `PUSH_REPORT_UNSUPPORTED`. A report covers the pushed commit when the tree of its `commit` equals the tree of the pushed commit and it is a full report (`base` null, `full_base` its own commit), or a report of the changes with an unbroken chain: its `base` is the `commit` of an older report, down to the full report whose `commit` is the `full_base` of all of them, and for each file of its `delta.files` the SHA-256 in `delta.hashes` equals that of the exported file (absent on both sides counts as equal), so that a review made on a working copy with uncommitted changes does not cover another state. Chain members other than the newest are not compared with the export; a full report is compared by tree only. No covering report is `PUSH_REVIEW_NOT_COVERING`, no report at all `PUSH_REVIEW_MISSING`.
- **Findings.** The state of a finding number is its entry in the newest report that holds it (R65). A confirmed finding that cites a file of the push, or no file at all (it cannot be placed, so it counts), stops the push with `PUSH_FINDING_CONFIRMED`; the person resolves it with the review or marks it decided. Open findings under the same rule are named on stderr and never stop the push. Whether a cited file is stale is not asked: the covering report was made for the pushed tree and judged the stale findings anew (R66).
- **Limits.** `--no-verify` cannot be prevented; `dm-verify.yml` (R44) runs the checks and the tests on every push, but not the review, which needs a model. A host-side rule against pushes without a review is outside this plugin. Existing plugins receive the hook with the next `/plugin-manager:setup`.

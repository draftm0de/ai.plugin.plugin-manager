# Plugin Manager scope / Umfang des Plugin Managers

Status: confirmed

Goal: The Plugin Manager creates plugin and marketplace repositories, keeps them current on one set of standards, documents, changes and reviews them.

Requirement ids are stable and never reused; R2, R3, R5, R7, R8, R19, R29 and R49 are withdrawn. Every requirement states only the current target; history lives in Git.

## R1: No backwards compatibility

Status: confirmed
Acceptance: Only current documented formats and entry points are supported. Reject obsolete formats without automatic inference, migration or modifying user data.
Source: skills/_shared/WORKFLOWS.md
Source: scripts/plugin.py
Source: skills/_shared/scripts/workflows.py
Source: skills/_shared/scripts/documentation.py
Test: tests/integration/update/test_documentation.py
Test: tests/integration/plugin_create/test_workflows.py
Test: tests/integration/test_shared_installer.py

## R4: Complete skeleton documentation and report creation checks

Status: confirmed
Acceptance: New skeleton documentation contains localized, evidence-based scaffold content without unresolved placeholders for every selected language. This applies to the pages written at creation; pages that `docs` creates later may carry open placeholders as R53 says. No domain capabilities or test success are invented. Existing user prose is preserved (for a plugin: an existing README and every existing page below docs/ except docs/architecture.md, docs/prerequisites.md and docs/license.md) and its validation failures remain visible. Creation checks the actual structure and documentation of the created plugin and the structure of the marketplace it is associated with (the marketplace documentation is checked by `docs` and `verify`, not at creation), reports their results separately from licensing, pending functional acceptance and unexecuted tests/host checks, and does not claim completion on failed checks.
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/flows/configure.md
Test: tests/integration/plugin_create/test_workflows.py

## R6: Decide, implement and persist licensing

Status: confirmed
Acceptance: Before creation writes, the agent reuses an unambiguous existing target license or explicit session decision; otherwise it asks for a license or explicit deferral and waits for the answer. Silence is not deferral and conflicts require clarification. The completion report identifies a deferred decision as unresolved and distinguishes a selected license from files actually created. `create --kind plugin` requires an explicit license identifier or explicit deferral before writes. A selected MIT license creates the standard license with confirmed copyright year and holder; another selected license uses an explicitly confirmed complete file without alteration. Missing inputs, unsupported templates and conflicting existing license files fail before plugin/marketplace writes. Existing matching license bytes are preserved. Selected licensing appears in plugin and derived host manifests, and the decision is persisted with its license file in `docs/license.md`; no README gets a license line. Explicit deferral is persisted without claiming a license. Final checks distinguish implemented, deferred and inconsistent licensing; existing prose is preserved and missing licensing documentation is reported.
Source: skills/_shared/scripts/licensing.py
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/flows/configure.md
Source: skills/_shared/templates/licenses/record.md
Source: skills/_shared/templates/licenses/record-deferred.md
Source: skills/_shared/references/workflows.md
Test: tests/integration/plugin_create/test_licensing.py
Test: tests/integration/plugin_create/test_generated_texts.py
Test: tests/behavior/plugin_create_acceptance.md

## R9: Project-scoped operator language for generated plugins

Status: confirmed
Acceptance: Every newly generated plugin ships the shared operator-language helper and its reference. Before setup/domain interaction, a missing project preference is asked alone and persisted only after an explicit answer. Later calls reuse it, including bare slash commands and new sessions. An explicit change updates only that project's preference. Content/documentation languages remain independent; invalid state is rejected without mutation. Future skills preserve the same gate. The reference opens with the section "How a skill uses the language", which `skills.md` makes binding for every skill; under it a skill that writes resolves an unknown language first, while a read-only skill asks and saves nothing and uses the language of the person's text, else English.
Source: skills/_shared/templates/plugin/sync/skills/_shared/scripts/operator_language.py
Source: skills/_shared/templates/plugin/sync/skills/_shared/references/operator-language.md
Source: skills/_shared/templates/plugin/sync/skills/_shared/references/operator-language-helper.md
Source: skills/_shared/scripts/workflows.py
Test: tests/integration/plugin_create/test_workflows.py
Test: tests/contracts/test_skill_entrypoints.py
Test: tests/behavior/operator_language_acceptance.md

## R10: Manager copy and delivery of the operator-language building block

Status: confirmed
Acceptance: The generator template remains the canonical source of the operator-language helper and reference; the Manager ships byte-identical standalone copies under skills/_shared/ as a delivery requirement. Of the project metadata, the plugin generator template ignores exactly /.project/operator.json and /.project/review/ for these purposes (no blanket .project/ rule, no duplicates; the rule for the local marketplace path belongs to R21); a newly created plugin repository receives them with that template. The setup side of these rules, adding them to an existing repository, is R11. `create --kind plugin` ships helper and reference, never runs the helper and stores no preference. The helper does not edit .gitignore. Their delivery by skeleton sync is R16; their use by skills follows the skill standard.
Source: skills/_shared/scripts/operator_language.py
Source: skills/_shared/references/operator-language.md
Source: skills/_shared/scripts/workflows.py
Test: tests/unit/operator_language/test_validation.py
Test: tests/integration/operator_language/test_cli.py
Test: tests/integration/plugin_create/test_operator_language_delivery.py

## R11: The setup skill sets up operator language and missing shared development files

Status: confirmed
Acceptance: The setup skill (/plugin-manager:setup), for an explicitly selected folder (never the installation of the running Manager; the Manager's own repository is a normal plugin), checks operator language and the closed list of managed files of the configured kind (R16) without writes, stops on technical conflicts before any write, asks for a missing language, then adds only missing files/folders from the generator template, ensures the exact ignore rules /.project/operator.json and /.project/review/ before the first language write (a marketplace or a plugin created earlier included; the rest of the .gitignore stays unchanged), stores the language through operator_language.py and records the verified files in the skeleton lock (R16). The skeleton setup never changes the bytes of an existing file; changing and removing existing files is governed only by R12. Besides the managed files that R12 replaces or removes after the person's decision, the only existing files a setup run may modify are .gitignore (adding the exact rules; for a plugin or marketplace the generator also adds the missing rules of its ignore template to the .gitignore of the repositories involved), .project/operator.json, the configuration evidence, the skeleton lock and the ignored local file of the running plugin under .project/plugins/ (R15, R16, R21), and, when a plugin is associated with a marketplace or moved to another one, the marketplace.json, the ignored local file .local/marketplace.json and the host catalogs of the marketplaces involved (R21), and, when a plugin or a marketplace is created or the marketplace of a plugin is associated, the `marketplace_url` of an existing docs/documentation.json (R35). Technical errors (symlink, wrong type, unreadable, filesystem errors) are reported as such, never as content deviations, and stop further writes; the message says in one sentence whether anything was changed, and the next status shows what exists. Concrete read-only requests only run the status. The state helper runs no Git; setup installs nothing, uses no network and runs no target code, and its only Git use before a generator is the read-only check of R12. Other plugins and host activation by slash command are not part of this requirement.
Source: skills/setup/scripts/setup_state.py
Source: skills/setup/SKILL.md
Test: tests/integration/project_setup/test_setup.py
Test: tests/contracts/test_plugin_manager_entry.py

## R12: The setup skill dispatches by state: language, configuration, skeleton, sync

Status: confirmed
Acceptance: `/plugin-manager:setup` reads a write-free status of an explicitly selected folder and runs exactly the flow that is needed, re-checking after every completed flow; the order is that of R17. An acting call first settles the operator language, then (unless the status is ready, R18) checks without writes that the folder is a Git repository with a GitHub address as origin; otherwise it stops with one message that names only the missing commands (R26), and setup never runs them. A folder without a product file (`plugin.json` or `marketplace.json`) is accepted only when it holds nothing but Git and IDE folders, a valid `.gitignore` and valid project metadata (the managed `CLAUDE.md` is accepted too, R13; any other skeleton path is other content); other content, an invalid `plugin.json` or the embedded Manager stop before any write. Managed files are synchronized per file: a missing file is copied; an identical or stale-pair file is corrected without a dialogue; a deviation the person accepted before stays accepted; an untouched copy whose source changed is updated and named by path; in every other case the person decides between keeping the local file and adopting the template (the fixed choices of R55), asked without showing contents, so an edited or deliberately kept file is never replaced silently. Cancellation, silence or a preselection decide nothing, and a decision holds only for the pair shown. A managed file whose source was removed is deleted automatically only when the lock proves it untouched; otherwise the person decides between keeping and deleting the local file (the fixed choices of R55); foreign files, needed folders and the project root are never deleted. Extra local files are kept. Status writes nothing and reports updates, questions, kept files, removals and unowned files separately. Configuration runs in the same call through the generator (R14, R17); inputs, GitHub origin and marketplace are asked or reported as prerequisites, never invented. Ready is not product acceptance; concurrent writers are organizationally excluded.
Source: skills/setup/scripts/setup_state.py
Source: skills/setup/SKILL.md
Source: skills/setup/flows/language.md
Source: skills/setup/flows/skeleton.md
Source: skills/setup/flows/configure.md
Source: skills/setup/flows/sync.md
Source: skills/setup/flows/entry.md
Source: skills/_shared/scripts/workflows.py
Test: tests/integration/plugin_create/test_prerequisites.py
Test: tests/integration/project_setup/test_fresh.py
Test: tests/integration/project_setup/test_sync.py
Test: tests/integration/project_setup/test_removal.py
Test: tests/contracts/test_plugin_manager_entry.py

## R13: Managed Claude compatibility file

Status: confirmed
Acceptance: The plugin generator and the skeleton flow of the setup skill share a CLAUDE.md template containing only an English compatibility comment and @AGENTS.md; all agent instructions belong in AGENTS.md. It is a managed file, copied and synchronized under R12 like every other. The same file applies to every kind (plugin, marketplace) and to this repository itself; a differing "Project instructions" variant is not used. A fresh folder containing this file remains initializable.
Source: skills/_shared/templates/plugin/sync/CLAUDE.md
Source: skills/_shared/templates/marketplace/sync/CLAUDE.md
Source: skills/setup/scripts/setup_state.py
Test: tests/integration/project_setup/test_setup.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_fresh.py

## R14: Guided creation through the setup skill

Status: confirmed
Acceptance: Plugin creation has no separate public skill or command wrapper: the configuration flow of the setup skill owns the guided instructions and uses the internal `create --kind plugin --skeleton` generator. Licensing (R6), preservation and creation checks (R4) are required; marketplace associations are R21. Creation uses the saved operator-language gate of R12; documentation languages are resolved independently and never determine the operator language implicitly. Missing inputs are collected with the host's structured question tool in small coherent groups; an unknown conversation language is asked alone first and the agent waits; confirmed inputs are not asked again; without such a tool the agent says so and asks one concise question at a time. No target writes occur while required answers are missing. Creation makes only a new nonfunctional skeleton: the dialogue offers no skill import or mode choice and asks for no source skill path, and the helper rejects --source and --import before writes, also together with --skeleton, leaving existing source directories and target or marketplace data unchanged (other actions keep their own source-reading options). An existing target product is rejected before licensing validation or creation writes, even with missing or conflicting licensing arguments; setup does not recreate it: it names the existing product and stops (the one exception, a confirmed earlier run, is in R17), because a root product file is no configuration evidence (R15) and a project without that evidence is not ready (R17); existing files and marketplace entries stay unchanged.
Source: skills/setup/flows/configure.md
Source: skills/_shared/references/workflows.md
Source: skills/_shared/scripts/workflows.py
Source: skills/_shared/templates/skeleton-skill/entry.md
Source: skills/_shared/messages/plugin/neutral.json
Test: tests/contracts/test_skill_entrypoints.py
Test: tests/contracts/test_plugin_manager_entry.py
Test: tests/behavior/plugin_create_acceptance.md
Test: tests/integration/plugin_create/test_workflows.py
Test: tests/integration/plugin_create/test_generated_texts.py

## R15: Workpackage configuration evidence per running plugin

Status: confirmed
Acceptance: The setup skill keeps the configuration evidence of the running plugin in the committed file `.project/plugins/plugin-manager/config.json`. It states the plugin, the kind (plugin or marketplace), the created artifact, the time of configuration and, for a kind that needs a marketplace, the identity of that marketplace (its name); for every other kind there is none. A workpackage is configured only if this file is valid; a root `plugin.json` or `marketplace.json` is a product, never evidence, and evidence of other plugins does not configure this one. The file is written only after a successful configuration run and, for a kind that needs a marketplace, only when the association exists (R21); otherwise the run is refused with the request to fix the assignment at the marketplace, whose catalog must list the plugin with its repository address, and writes nothing. An unsupported file (older format, missing, unreadable, extra, wrong-type, unknown-kind or plugin-mismatching content, a partial or unexpected marketplace property) is reported as a conflict before any write, stays unchanged and is never migrated. Status reports plugin, configured and kind. The machine-specific path of the marketplace is never part of the file (R21).
Source: skills/setup/scripts/setup_state.py
Source: skills/setup/SKILL.md
Test: tests/integration/project_setup/test_workpackage_config.py

## R16: Skeleton per kind: synced files and seed files

Status: confirmed
Acceptance: Every kind delivers its managed files in two classes: files kept in sync (copied unchanged, recorded in the skeleton lock and synchronized under R12) and files created once when missing (never synchronized). What the Manager delivers is the only statement of a file's class; no requirement repeats the lists. The skeleton lock records which files were verified and with which content; an older, unknown or invalid lock is rejected before any write, left unchanged and never migrated, and the former location of the lock is unsupported (no read, migration or deletion). The generated hash file is the expected value: a deviating, missing or unlisted template source, an invalid hash file or a path listed as file and as removed stops setup before any write with a concrete reason, and `verify` reports the same (R47). A marketplace additionally has derived host catalogs, produced and checked by commands of the marketplace. Setup flows and the state helper are no part of a generated plugin. The generators write exactly the ignore rules `/.project/operator.json` and `/.project/review/` (R11, R65) and `/.project/plugins/*/local.json`; the marketplace side keeps `.local/`.
Source: skills/setup/scripts/setup_state.py
Source: scripts/build_hashes.py
Source: skills/setup/scripts/state/context.py
Test: tests/integration/project_setup/test_workpackage_config.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_sync_files.py
Test: tests/unit/skeleton_hashes/test_skeleton_hashes.py

## R17: Dispatch order and kind selection

Status: confirmed
Acceptance: The status priority is: technical conflict (stop), operator language missing (language), workpackage not configured for the running plugin (configure), skeleton additions or evidence missing (skeleton), managed file needing a decision (sync), otherwise ready. The configure flow first asks "plugin or marketplace?" (explicit answer, no preselection); plugin starts the plugin setup flow, marketplace the marketplace flow (R20); an existing root plugin.json is named and stops the plugin branch, unless the person explicitly confirms that it comes from an earlier run of this flow that stopped before the configuration evidence was recorded (that run is resumed at recording). A marketplace.json in the root is no conflict once the kind is marketplace. The generator creates the managed skeleton files that are missing and never replaces, judges or fails on a synchronized one that already exists (an existing seed file that differs from the generator's content stops it before any write, R20; for a plugin only a differing existing docs/architecture.md, docs/prerequisites.md or docs/license.md stops it, while an existing README and any other existing page below docs/ are kept unchanged and stop nothing); the skeleton flow only records the evidence for a file that is already there and identical, without reporting it as foreign or as a conflict, and skeleton differences are resolved by the skeleton and sync flows after the configuration evidence exists. Flow success is re-checked by status; after configuration both the evidence of R15 and the skeleton files of the chosen kind exist.
Source: skills/setup/scripts/setup_state.py
Source: skills/setup/SKILL.md
Source: skills/setup/flows/configure.md
Test: tests/integration/project_setup/test_workpackage_config.py
Test: tests/contracts/test_plugin_manager_entry.py

## R18: Ready output

Status: confirmed
Acceptance: When status is ready, the setup skill outputs only one line that names the kind (plugin or marketplace), the configured repository (not the running Manager) and the status "fully configured", in the operator language, and waits; after a writing run only the file lists of R50 stand above it. The wording of the line stands in `skills/setup/SKILL.md` and `skills/setup/flows/entry.md`. Skeleton deviations and other details are not listed unless asked.
Source: skills/setup/SKILL.md
Source: skills/setup/flows/entry.md
Test: tests/contracts/test_plugin_manager_entry.py

## R20: Marketplace setup is part of the setup skill

Status: confirmed
Acceptance: The marketplace setup is a flow of the setup skill, not a skill of its own; the complete procedure is that flow (no reference to a separate skill). The setup asks "Plugin or marketplace?" first (R17), applies the dialogue rules shared by both kinds and hands over to the marketplace flow for the marketplace. The cloned marketplace folder is the working folder. Technical name (kebab-case), display name and owner/publisher are asked one at a time or in small coherent groups, never invented and never taken from the Git author; an existing marketplace.json supplies missing values ; the marketplace needs a Git repository with a GitHub address as origin (R12) but records no repository of its own. Nothing is written before the facts are answered. Creation is followed by the configuration evidence, and then status leads to the skeleton flow and ready. Repeating the operation is idempotent; an identity conflict stops without writes; a plugin repository (plugin.json) is no marketplace. As in R17 the generator neither judges nor replaces an existing synced file of the marketplace (a deviating one stays byte-identical and surfaces as a sync decision afterwards); seed files never change existing files. An existing marketplace.json or host catalog whose bytes differ from what the generator would write for the same content stops the creation before any write (the generator never rewrites it); the person aligns or removes that file.
Source: skills/setup/flows/marketplace.md
Source: skills/setup/flows/configure.md
Source: skills/_shared/scripts/workflows.py
Test: tests/contracts/test_plugin_manager_entry.py
Test: tests/contracts/test_skill_entrypoints.py
Test: tests/integration/marketplace_create/test_workflows.py

## R21: Marketplace association is a flow of the setup skill; a plugin belongs to exactly one marketplace

Status: confirmed
Acceptance: A plugin belongs to exactly one marketplace; the association is a mandatory property of its configuration (R15): the committed configuration evidence carries the marketplace name, the ignored local file the path of the checkout on this machine. Setting, changing or moving it is a flow of the setup skill, which asks the local path of the target marketplace as an explicit choice (a suggestion is not a selection). It requires valid configuration evidence of a kind that needs a marketplace and a target that is structurally a marketplace; plugin and marketplace are separate repositories, a plugin identity may not belong to another repository, and the ignore rules must be effective. The same marketplace is idempotent (a fresh clone or moved checkout only gets its local file); a renamed marketplace at the same checkout is an identity update only. Changing to another marketplace is one rollback-capable change: entry in the new marketplace, removal of exactly this plugin's entry from the old one, regenerated host catalogs of both, identity and path. If the old marketplace is not available locally, the change is refused unless the person explicitly drops the local reference, which is reported together with the catalog line that remains to be removed there. The first association happens through plugin creation, which refuses an existing association to another marketplace. The association never commits, pushes, installs or publishes and names the changed files left unversioned. `status` reports the association read-only (ok, path missing, path invalid, mismatch, unsupported), never gates ready and treats a missing local file as a hint. A plugin repository has no local installation of its own (R43).
Source: skills/setup/flows/associate.md
Source: skills/setup/SKILL.md
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/scripts/setup_state.py
Test: tests/integration/associate/test_associate.py
Test: tests/integration/associate/test_workflows.py
Test: tests/integration/modify/test_modify.py
Test: tests/integration/project_setup/test_association_status.py
Test: tests/integration/project_setup/test_workpackage_config.py
Test: tests/contracts/test_plugin_manager_entry.py
Test: tests/contracts/test_skill_entrypoints.py

## R22: Uniform generator operations

Status: confirmed
Acceptance: The generator command line has exactly the operations `create --kind marketplace|plugin` and `associate`. Any other subcommand is an invalid call (its finished message and exit 1 as in R26, no alias, nothing written). `create` requires a known `--kind`; an argument that belongs to the other kind, or a plugin without `--marketplace`, is an invalid call before any write (same message and exit 1); the other facts a kind needs (name, display name, owner or author, licence) are asked for as facts, and when they are missing the call stops before any write, the clone of a missing checkout included, with the code of that fact (R6, R20); the description is no required fact of a plugin: a missing one is replaced by the default text of the skeleton. The answers name their operation in `action`: create-marketplace, create-plugin, associate.
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/flows/configure.md
Source: skills/setup/flows/marketplace.md
Test: tests/integration/plugin_create/test_create_cli.py
Test: tests/integration/plugin_create/test_missing_facts.py

## R23: Skill set of the Manager: setup, docs, modify, verify, review

Status: confirmed
Acceptance: The Manager offers exactly five public skills, each invoked as `/plugin-manager:<skill>`; the call selects the instructions, no first-argument routing exists. A skill never performs the task of another one. No skill commits, pushes or publishes: the person does that. The kind (plugin or marketplace) is never a call argument: `setup` asks it once (R17), `modify` reads it from the configuration evidence (R15), `docs` from the files of the repository (marketplace.json without plugin.json is a marketplace, otherwise a plugin) and runs only on a repository the gate reports as configured, `verify` and `review` detect it (`--kind auto`, ambiguous roots are rejected) and pass no `--kind` themselves; only the check scripts `structure.py`, `standards.py` and `standards_check.py` accept an explicit `--kind` as a development option.
- `setup`: the state-guided skill (R11, R12, R17, R18, R21). It is the only skill that brings a repository into the configured state: operator language, configuration, skeleton, template sync, marketplace association. It may be called repeatedly; on a configured and synchronous repository it only prints the ready line (R18).
- `docs`: creates the documentation structure in the repository-selected languages, writes the generated pages anew and reports what is still open; it writes no texts of a person (R53), invents no capabilities or test results and generates no screenshots.
- `modify`: changes name, display name and description of a plugin or marketplace (R24).
- `verify`: read-only structural verification; no writing helper, no target code execution. A passed check is no product acceptance.
- `review`: compares target, code and texts and then leads the person through resolving the contradictions (R60, R64).
- State rule: every skill first runs the read-only `status`. `setup` runs the open flow. `docs` and `modify` stop with the reason and a pointer to `/plugin-manager:setup` when `next` is not `ready`, in the message layout of R25 and the language of R26, and write nothing; when the host offers a structured question tool, they ask once whether to run `/plugin-manager:setup` now: on yes the skill hands over to `setup` and ends, on no or without an answer it ends, and it never runs a setup flow itself. The gate stores nothing, asks no language and never guesses one (R9, R10). `verify` continues and reports a pending setup or sync as a finding; `review` does the same for its comparison and writes nothing until the repository is ready (R64). Only `setup` writes the configuration evidence, skeleton files and sync decisions.
- The five skill descriptions name their task and boundary; `setup` states that it brings a repository up to date and may be called repeatedly.
- Generated plugins receive no setup flow and no setup_state.py; each plugin defines its own skills.
Source: skills/setup/SKILL.md
Source: skills/docs/SKILL.md
Source: skills/modify/SKILL.md
Source: skills/verify/SKILL.md
Source: skills/_shared/flows/gate.md
Source: skills/setup/scripts/setup_state.py
Test: tests/contracts/test_skill_set.py
Test: tests/contracts/test_plugin_manager_entry.py
Test: tests/integration/project_setup/test_gate.py
Test: tests/integration/plugin_create/test_no_entry_delivery.py

## R24: Skill modify

Status: confirmed
Acceptance: `/plugin-manager:modify` (a dry run shows the consequences and writes nothing) changes what a plugin or marketplace repository states about itself. The kind comes from the configuration evidence (R15), never from the call. Like `docs` it first passes the gate of R23 and stops with the reason and a pointer to `/plugin-manager:setup` when the repository is not ready. The dialogue asks what to change (name, display name, description), shows the consequences before any write and writes only after the person's explicit yes; it validates the values (technical name in lowercase kebab-case, display name and description not empty) and changes nothing when they already match.
- Plugin: name, display name and description; the derived host manifests are regenerated and, on a rename, the configuration evidence follows. The catalog entry of the plugin in its marketplace is updated in the same rollback-capable change when the checkout named by the local association is available (R21); otherwise the answer says the entry remains and names the values to change there. The repository name and URL stay. A name already registered in the marketplace for another repository is refused before any write.
- Marketplace: name and display name with the derived host catalogs. On a change of the name the answer lists the plugin checkouts known to the marketplace as affected plugins (a change of the display name alone lists none); modify never writes into them. A plugin repository takes the new marketplace name through the association flow (R21).
- The answer states what changed, from and to, whether a catalog entry remains and which plugins are affected; call forms and documentation are refreshed through `/plugin-manager:docs`; the changed files are committed files left unversioned, and the person commits and pushes them. modify never commits, pushes, installs or publishes.
- Not part: keywords, category, icon, default prompts, owner, the repository URL, rewriting documentation or tests, and the marketplace association (stays in `setup`).
Source: skills/modify/SKILL.md
Source: skills/modify/scripts/modify.py
Source: skills/_shared/scripts/workflows.py
Test: tests/integration/modify/test_modify.py
Test: tests/contracts/test_skill_set.py

## R25: Messages to the person are plain

Status: confirmed
Acceptance: Every error message the Manager skills show follows `docs/standards/messages.md` (layout, address, both call forms, nothing technical); the Manager also avoids the word transaction in every message to the person (instruction texts for the model and this scope are not such messages). The message is written as the reply itself, never only in a status or summary field of the host. Known causes (R26) use the wording of the message files (R30). For a cause without a wording the message states what was or was not changed, the ways are to call the same skill again and to run `/plugin-manager:verify`, and no message carries raw error text. Only for a failure of the host that no script reported, and for a conflict that `status` answers (the field `reason` holds its technical detail), the model, when the host offers a structured question tool, asks one question whether to show the raw text it saw or that `reason` (shown once, as quoted technical text, on yes). `skills/_shared/references/messages.md` points to the standard and holds only what the Manager adds for the model (the finished text is written unchanged, the commands that print it, unknown causes); no skill, flow or reference repeats the layout of the standard, every skill and failure flow points to that reference, and the gate stop (R23) uses the same layout. The helper errors a person can reach through a skill name the command to run and carry no tool output.
Source: skills/_shared/references/messages.md
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/scripts/state/reporting.py
Test: tests/contracts/test_skill_set.py
Test: tests/integration/plugin_create/test_git_messages.py
Test: tests/integration/project_setup/test_gate.py
Test: tests/unit/behavior/test_skill_cases.py

## R26: Failures become their message in Python

Status: confirmed
Acceptance: Every script of the Manager that a skill starts, every check script of `scripts/verify/` in every repository, the shipped `scripts/plugin.py` of a plugin, the shipped `scripts/marketplace.py` and `scripts/local_plugins.py` of a marketplace, the test tools `scripts/run_tests.py`, `tests/behavior/run_cases.py` and `tests/behavior/model_call.py`, and `operator_language.py` report a failure the same way, through the command frame of R30: the finished message of `docs/standards/messages.md` on stderr and exit 1, with no raw error text, no traceback and no JSON answer. This includes an invalid call (the message for invalid input, no argparse text, no other exit code) and a failure nobody foresaw (cause not known). The language is the one passed with `--message-language`, else the saved operator language of the target (for a test tool: of its repository), else English (German or English; of a language tag the primary language counts, so de-AT is German). The findings a check answers with are English unless `--message-language` names another language, as in CI. A check names the action of its caller (`--skill review`, else verify). The message has a sentence about what was changed (for a cause that is not known: that this is not known, unless the call knows that nothing was changed, as a check that only reads does). An error a check did not foresee is not one of its findings but such a failure. The Manager's texts hold the known causes (no Git, Git not installed, a plugin folder without Git or GitHub address with both steps in one message, no GitHub address, a folder inside another repository, an address that is not plain or differs, a folder that is no marketplace, other content, differing files, an unsupported format, not configured, invalid input of `modify`) and the closed gate. The closed gate (R23) stays an answer of the state helper in the same layout, and a check that finds problems stays a result with exit 1 (a root that is ambiguous or of the wrong kind for the check is such a finding); the read `status` likewise answers a conflict, also a technical one while reading, as a result with exit 1 that carries the finished message and holds the technical detail only in the field `reason` of the conflict, which the question `technical_details` shows on request; none of these is a failure. A failure of the host that no script reported has its finished message from `messages_base.py --skill <skill>` as the standard states it; the Manager has no second command for it. The tests and model cases are those the section "Evidence" of that standard names.
Source: skills/setup/scripts/state/messages.py
Source: skills/_shared/scripts/messages_base.py
Source: skills/_shared/messages/plugin/de.json
Source: skills/_shared/messages/plugin/en.json
Source: skills/_shared/messages/plugin/neutral.json
Source: skills/setup/scripts/state/cli.py
Source: skills/_shared/scripts/workflows.py
Source: skills/modify/scripts/modify.py
Source: skills/_shared/references/messages.md
Source: skills/_shared/flows/gate.md
Test: tests/unit/messages/test_messages.py
Test: tests/contracts/messages/test_catalogue.py
Test: tests/integration/plugin_create/test_prerequisites.py
Test: tests/integration/project_setup/test_gate.py
Test: tests/unit/behavior/test_skill_cases.py
Test: tests/contracts/test_one_failure_path.py
Test: tests/integration/test_failure_path.py
Test: tests/integration/distribution/test_failure_messages.py
Test: tests/contracts/test_delivered_failure_codes.py
Test: tests/integration/distribution/test_tool_failures.py

## R27: One set of standards for every plugin

Status: confirmed
Acceptance: Every plugin repository carries the same five standards under `docs/standards/` (`coding.md`, `messages.md`, `testing.md`, `skills.md`, `documents.md`), delivered and kept current by the Manager as managed files (sync, per-file decision on a deviation as for every managed file), and read by the agent before implementing: the managed `AGENTS.md` (R28) tells to read them and imports them for Claude Code. Their content stands only in these files. They have no plugin-specific exceptions; a deviation is a finding, never an accepted state, and where `SCOPE.md` contradicts a standard, the standard wins. `verify` reports read-only, as a structural error: a missing or changed standard, and standard text copied into `SCOPE.md` or `CUSTOM.AGENTS.md`. `documents.md` states which document holds which kind of fact; whether `SCOPE.md` holds tasks or solution text instead of requirements is not read mechanically. `review` (R60) additionally compares SCOPE and source with the standards, including what cannot be decided mechanically, and reports contradictions with the standard, path and line; it never changes a standard, and it changes SCOPE only on the person's answer (R64). Marketplace repositories receive none of these five standards; their managed scope is R41. The Manager is a plugin and follows the same standards (its own copies equal the managed files).
Source: skills/_shared/templates/plugin/sync/docs/standards/coding.md
Source: skills/_shared/templates/plugin/sync/docs/standards/messages.md
Source: skills/_shared/templates/plugin/sync/docs/standards/testing.md
Source: skills/_shared/templates/plugin/sync/docs/standards/skills.md
Source: skills/_shared/templates/plugin/sync/docs/standards/documents.md
Source: skills/_shared/templates/plugin/sync/AGENTS.md
Source: skills/_shared/manifests/plugin.sync.json
Source: skills/_shared/scripts/verify/structure.py
Source: skills/_shared/scripts/plugin_audit.py
Source: skills/_shared/references/scope-review.md
Source: skills/_shared/scripts/verify/standards.py
Test: tests/contracts/verify/test_standards.py
Test: tests/integration/verify/test_standards.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_setup.py

## R28: Common agent instructions are managed, plugin-specific ones are the plugin's

Status: confirmed
Acceptance: Every plugin repository has two instruction files with separate owners. `AGENTS.md` carries the rules common to all plugins; the Manager delivers it as a managed file (sync, per-file decision on a deviation; the Manager converts nothing silently). `CUSTOM.AGENTS.md` holds only what is specific to the plugin; the generator seeds it once and the Manager never manages, overwrites or deletes it. A missing `CUSTOM.AGENTS.md` is not an error. For Claude Code, `AGENTS.md` imports `CUSTOM.AGENTS.md` and the five standards, and `CLAUDE.md` stays limited to importing `AGENTS.md`; other hosts read the named files as text. `verify` reports, read-only, a missing or changed `AGENTS.md` and standard text copied into `CUSTOM.AGENTS.md`; whether `CUSTOM.AGENTS.md` weakens a rule is a task of `review`. The same two files for marketplace repositories are R41.
Source: skills/_shared/templates/plugin/sync/AGENTS.md
Source: skills/_shared/templates/plugin/seed/CUSTOM.AGENTS.md
Source: skills/_shared/templates/plugin/sync/CLAUDE.md
Source: skills/_shared/manifests/plugin.sync.json
Source: skills/_shared/scripts/verify/structure.py
Source: skills/_shared/scripts/plugin_audit.py
Source: skills/_shared/scripts/verify/standards.py
Test: tests/integration/verify/test_standards.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_setup.py
Test: tests/integration/project_setup/test_sync.py

## R30: Shared failure messages for plugins

Status: confirmed
Acceptance: Every plugin receives, as managed files, the module `skills/_shared/scripts/messages_base.py`, the base texts `skills/_shared/messages/base/de.json` and `en.json` and a language helper whose failures carry codes. Where texts stand and where the layout is built is stated in `docs/standards/messages.md`; only that format is read, a catalogue in code is not supported. The base texts hold the layout sentences and the failures every plugin has (the failures of the language helper: invalid tag, missing project folder, a link in the path, a path that is no folder, an unsupported saved setting, an unsupported saved language value included, a saved setting that cannot be read or written; invalid call arguments; the "not known" failure; the failures of the push gate, `PUSH_*`; the failures of the mechanical checks of `verify`, whose findings are the finished messages of coded failures in both languages) and the notices a command prints beside its result. `messages_base.py` also holds the failure class, the texts as an explicit context (their folder is required; there is no default context, R61), the language choice (anything but German or English falls back to English), the name of the running plugin read from its `plugin.json` and the command frame `run` that every script of a skill uses, the Manager's included (option `--message-language`; it takes the texts as a required parameter, parses the call, turns a bad call into `ARGS_INVALID`, prints a failure as its finished message and reports anything else as not known, never raw text or a traceback). `operator_language.py` raises failures with codes of the base texts and its command line prints the finished message (options `--skill` and `--message-language`), never raw error text or a traceback; its other behavior is unchanged. The Manager ships byte-identical copies of the two scripts and the base texts. Whether a plugin follows the standards beyond what `verify` can read is a task of `review`.
Source: skills/_shared/templates/plugin/sync/skills/_shared/scripts/messages_base.py
Source: skills/_shared/templates/plugin/sync/skills/_shared/messages/base/de.json
Source: skills/_shared/templates/plugin/sync/skills/_shared/messages/base/en.json
Source: skills/_shared/templates/plugin/sync/skills/_shared/scripts/operator_language.py
Source: skills/_shared/templates/plugin/sync/docs/standards/coding.md
Source: skills/_shared/templates/plugin/sync/docs/standards/messages.md
Source: skills/_shared/templates/plugin/sync/skills/_shared/references/operator-language.md
Test: tests/unit/messages/test_messages.py
Test: tests/contracts/messages/test_catalogue.py
Test: tests/contracts/payload/test_payload_complete.py
Test: tests/unit/messages/test_messages_base.py
Test: tests/contracts/messages/test_base_catalogue.py
Test: tests/integration/operator_language/test_cli.py
Test: tests/unit/operator_language/test_validation.py
Test: tests/integration/plugin_create/test_generated_texts.py

## R31: Model tests of a plugin: the managed runner and its own runners

Status: confirmed
Acceptance: Every plugin receives the runner `tests/behavior/run_cases.py` as a managed file, identical everywhere; the rules for model tests stand in `docs/standards/testing.md`. The runner reads the cases of the plugin from `tests/fixtures/skills/cases.json` (without the file it reports `NOT RUN` and exits 0), starts a model only when called explicitly with `--cli claude|codex` (the managed make target `test-behavior` is such a call: it passes `--cli` with the value of `CLI`, default `claude`), through `model_call.py` (R59), and grades each answer deterministically against the expectation of its case. `--list` lists the cases without a model. `verify` does not run it. Whether a model carries out a task correctly is not a concern of the Manager, and a general engine for conversations over several turns is not part of this requirement.
Source: skills/_shared/templates/plugin/sync/tests/behavior/run_cases.py
Source: tests/behavior/run_review.py
Source: tests/behavior/run_skills.py
Source: skills/_shared/templates/plugin/sync/Makefile
Source: skills/_shared/templates/plugin/sync/docs/standards/testing.md
Test: tests/unit/behavior/test_run_cases.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/contracts/test_makefile_targets.py

## R32: verify checks the mechanical rules of the standards

Status: confirmed
Acceptance: Besides the managed files (R27, R28), `verify` reads a plugin repository and reports as a structural error, without running anything, what the standards fix mechanically: a missing `commands/<skill>.md` with several skills; a failure layout outside `messages_base.py`; a failure code used in a script (`Failure`, `failure`, `OperatorLanguageError`) that is not worded in both language files below `skills/_shared/messages/` (base or own), an error raised with a free text instead of a code unless the place is marked as caught there, languages of a folder that differ in codes or placeholders, and own files that carry a layout; and test folders other than those of `testing.md`, or a missing `__init__.py` on the way to a test file. All problems are listed in one answer with the path. What cannot be read mechanically stays with `review`. The checks apply to plugin repositories only.
Source: skills/_shared/scripts/verify/conventions.py
Source: skills/_shared/templates/plugin/sync/docs/standards/skills.md
Source: skills/_shared/templates/plugin/sync/docs/standards/testing.md
Test: tests/integration/verify/test_standards.py

## R33: The standards are checked in CI and, if the person activates it, before a commit

Status: confirmed
Acceptance: The managed workflow `dm-verify.yml` runs the check scripts (R51) in addition to the tests, so a missing, changed or violated standard fails the run. The copy of the standards check inside a plugin compares the standards and `AGENTS.md` with the source hashes recorded in the plugin's committed skeleton lock; without a readable lock it checks presence and the other rules only. Every plugin receives the managed, executable hook `githooks/pre-commit`, which runs the same checks and stays silent when they pass. Nothing activates the hook: only the person does, once per clone, with `make install-hooks`.
Source: skills/_shared/templates/plugin/sync/.github/workflows/dm-verify.yml
Source: skills/_shared/templates/plugin/sync/Makefile
Source: skills/_shared/templates/plugin/sync/githooks/pre-commit
Source: skills/_shared/scripts/verify/structure.py
Source: skills/_shared/scripts/verify/conventions.py
Source: skills/_shared/scripts/plugin_audit.py
Test: tests/integration/verify/test_standards.py
Test: tests/integration/project_setup/test_manifest.py

## R34: Documentation structure by kind

Status: confirmed
Acceptance: The user documentation of a repository has this structure in each selected documentation language; R4 applies to the pages written at creation, R53 to the pages `docs` creates later.

| Page | Plugin | Marketplace | Required headings (en / de) |
| --- | --- | --- | --- |
| `README.md`, `README.<lang>.md` | yes | yes | Plugin: an introduction without a heading, then Quick start / Schnellstart and Features (an icon may precede a heading) with one `### :<skill>` entry per skill (a short explanation of at most 200 characters and a link to its subpage). The start page is written by hand, never generated, and carries no footer; only this structure is checked. Marketplace: see R54 |
| `docs/<lang>/installation.md` | yes | yes | Claude (Claude Desktop App, Claude CLI); Codex (ChatGPT Desktop App, Codex CLI, ChatGPT Workspace); Update / Aktualisieren; Remove / Entfernen — one level-three section per surface, so that other pages can link to it |
| `docs/<lang>/skills.md` | yes | no | `# 🛠 Skills`, `## 📖 Skills`, one `### <skill>` per skill (generated) |
| `docs/<lang>/skills/<skill>.md` | yes | no | Description; Workflow; Example; Reads and writes / Beschreibung; Ablauf; Beispiel; Liest und schreibt (level two, free level-three headings below) |
| `docs/<lang>/concepts.md` | yes | yes | Marketplace; Plugin; Skill |
| `docs/<lang>/development.md` | yes | yes | Requirements / Voraussetzungen; Set up / Einrichten; Test locally / Lokal testen; Commands / Befehle; CI; Shared files / Gemeinsame Dateien (plugin only); Publish / Veröffentlichen (R42, R48) |
| `docs/<lang>/files.md` | yes | no | `# Shared files` / `# Gemeinsame Dateien`; the further headings are fixed by the check (R46) |

A newly created start page begins with the language switch and the links to the pages; its text is the person's (R53).

`docs/documentation.json` holds only the format version, the selected documentation languages with the default language and, where known, `marketplace_url`; a file with any other field is an unsupported format.

Generated pages (`installation.md`, `concepts.md`, `development.md`; in a plugin also `skills.md` and `files.md`) are written anew by `:docs` on every run, carry a footer saying that `:docs` creates them and are not synced files. A page at one of these paths that does not end with that footer is the person's: `:docs` stops before any write with the code `page_not_generated` and replaces nothing. For all of them except `skills.md`, `verify` requires the headings of level 1 to 3 one to one and in order. `skills.md` holds a fixed text and per skill its heading, call, the text of the section "Description" of its subpage and a link; `:docs` creates a missing subpage `docs/<lang>/skills/<skill>.md`, which then belongs to the person.

The pages `plugins`, `screens`, `faq`, `usage`, `storage` and `docs/<lang>/README.md` are not part of the structure. Existing user text is never converted, overwritten or deleted by the Manager.
Source: skills/_shared/scripts/verify/docs.py
Source: skills/_shared/scripts/documentation.py
Test: tests/integration/update/test_documentation.py
Test: tests/unit/verify/test_features.py

## R35: The installation page comes from the repository's data

Status: confirmed
Acceptance: `installation.md` is produced from facts, not written freely; it is a generated page (R34) with a fixed text and these facts: for a plugin its name (`plugin.json`), the name of its marketplace (configuration evidence) and the marketplace address. The address is read once from the `origin` of the marketplace checkout named in the local association and recorded as `marketplace_url` in `docs/documentation.json`; without a checkout or `origin` the page states it as open and the report names it; it is never invented. A marketplace uses its own `origin`. Steps that a host supports only through its interface (Claude Desktop) are described as that path, not as commands. The facts of the page (names, address) come from verified repository data. The host steps (the commands of the Claude and Codex command lines and the path through the interface of a host) are fixed text of the page templates, set deliberately by the maintainers of the Manager; they are not checked against the repository, and the Manager does not claim a host acceptance for them.
Source: skills/_shared/scripts/documentation.py
Test: tests/integration/update/test_documentation.py

## R36: The concepts page is generated

Status: confirmed
Acceptance: `docs/<lang>/concepts.md` (German and English) explains marketplace, plugin and skill in plain language and is the same for every repository of both kinds; only the navigation differs: a plugin also links its skills and shared-files pages. It is a generated page (R34).
Source: skills/_shared/scripts/documentation.py
Source: skills/_shared/templates/documentation/plugin/docs/en/concepts.md
Source: skills/_shared/templates/documentation/marketplace/docs/en/concepts.md
Test: tests/integration/update/test_documentation.py

## R37: verify checks the documentation structure

Status: confirmed
Acceptance: The documentation check reads, without executing anything, that the pages of R34 for the kind exist in every selected language with their required headings, that `skills.md` has exactly one entry per skill linking its subpage and every subpage has the required headings (marketplace: the start page has one entry per listed plugin under Plugins that links its README), that no unresolved placeholder remains, that local links resolve, that the icon `assets/icon.png` exists and is referenced in every start page and that no text names a path of a machine. Pages of the former structure are reported. Whether the prose is good is not checked. It is its own script (R51) and so part of `make verify`, the CI and the verify skill. Everything it finds is a warning: it never fails `make verify`, the CI or the pre-commit hook (in GitHub Actions it is shown as a warning annotation); whether the documentation is written is the developer's decision. An empty section of a hand-written page is named with what belongs there. Without `docs/documentation.json` no language is selected yet; nothing is checked and the result says `documentation: not_created`.
Source: skills/_shared/scripts/verify/docs.py
Test: tests/integration/verify/test_ci_checks.py
Test: tests/integration/update/test_documentation.py
Test: tests/integration/verify/test_standards.py
Test: tests/unit/verify/test_features.py

## R38: Writing styles of a plugin

Status: confirmed
Acceptance: The two optional style files of `skills.md` (`docs/style.md` for the documentation, `skills/_shared/references/style.md` for how the plugin talks with its user) belong to the repository; the Manager never changes or overwrites them. A new plugin or marketplace receives `docs/style.md` as a seed.
Source: skills/_shared/templates/plugin/seed/docs/style.md
Source: skills/_shared/templates/plugin/sync/docs/standards/skills.md
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_setup.py

## R39: The Manager is a separate plugin in its own repository

Status: confirmed
Acceptance: The Plugin Manager lives in its own repository (`ai.plugin.plugin-manager`) and is a plugin like any other: `setup`, `docs` and the other skills may target it, only the installation the running Manager was loaded from is never a target. No marketplace embeds a plugin: a marketplace entry with a local `path` is rejected by `verify` and by the catalog script with a concrete reason, never converted.
Source: skills/setup/scripts/state/detection.py
Source: skills/_shared/scripts/verify/structure.py
Source: skills/_shared/templates/marketplace/sync/scripts/marketplace.py
Test: tests/integration/project_setup/test_setup.py
Test: tests/integration/verify/test_marketplace_standard.py

## R40: The tests of the marketplace scripts are delivered with them

Status: confirmed
Acceptance: A marketplace receives, as synced test files, the tests of the scripts the Manager keeps in sync there: catalog generation, local development install, plugin packaging and the test runner. They use fictional data only and never read the marketplace's own `marketplace.json`, so adding or removing a catalog entry cannot break them. `setup` delivers and updates them like the other synced files, and the Manager runs the same files against its own templates, so there is one source. The person's own tests stay untouched.
Source: skills/_shared/templates/marketplace/sync/tests/contracts/test_marketplace_catalogs.py
Source: skills/_shared/templates/marketplace/sync/tests/contracts/test_local_plugins.py
Source: skills/_shared/templates/marketplace/sync/tests/contracts/test_plugin_payload.py
Source: skills/_shared/templates/marketplace/sync/tests/contracts/test_run_tests.py
Source: skills/_shared/manifests/marketplace.sync.json
Test: tests/integration/marketplace_create/test_managed_tests.py
Test: tests/integration/project_setup/test_manifest.py

## R41: Every marketplace has the same managed scope

Status: confirmed
Acceptance: Every marketplace has the same task, so its `SCOPE.md` is not written per repository: the Manager delivers it as a synced file (purpose, non-goals and the requirements for catalog, host catalogs, local development and current formats, each pointing to the synced script and test that cover it), together with `AGENTS.md`, which tells to read it and imports it and `CUSTOM.AGENTS.md` for Claude Code. Both follow the keep/adopt/delete rules of R12. What distinguishes a marketplace (name, owner, listed plugins) is stated in `marketplace.json`; `CUSTOM.AGENTS.md` is created once and holds only what is specific to the marketplace. `verify` reports, read-only, a missing or changed `SCOPE.md` or `AGENTS.md` and scope text copied into `CUSTOM.AGENTS.md`; it does not apply this to the catalog a plugin repository reads from its marketplace. An existing `SCOPE.md` or `AGENTS.md` that differs gets the per-file decision of `setup`; nothing is converted silently. A marketplace also receives, as synced files, `skills/_shared/scripts/messages_base.py` and the base texts `skills/_shared/messages/base/de.json`, `en.json` and `neutral.json`, so that its check scripts report a wrong call through the shared command frame (R26, R30).
Source: skills/_shared/templates/marketplace/sync/SCOPE.md
Source: skills/_shared/templates/marketplace/sync/AGENTS.md
Source: skills/_shared/templates/marketplace/seed/CUSTOM.AGENTS.md
Source: skills/_shared/scripts/verify/standards.py
Source: skills/_shared/templates/marketplace/sync/skills/_shared/scripts/messages_base.py
Source: skills/_shared/templates/marketplace/sync/skills/_shared/messages/base/de.json
Source: skills/_shared/templates/marketplace/sync/skills/_shared/messages/base/en.json
Source: skills/_shared/templates/marketplace/sync/skills/_shared/messages/base/neutral.json
Test: tests/contracts/verify/test_marketplace_standard.py
Test: tests/integration/verify/test_marketplace_standard.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/project_setup/test_marketplace_standard_decision.py

## R42: The development page is generated

Status: confirmed
Acceptance: `docs/<lang>/development.md` (German and English, one text per kind, identical in every repository of the kind) tells a developer what is needed and how a marketplace and a plugin are set up, tested locally and published. It is a generated page (R34), linked in the navigation of every documentation page.
Source: skills/_shared/scripts/documentation.py
Source: skills/_shared/templates/documentation/plugin/docs/en/development.md
Source: skills/_shared/templates/documentation/marketplace/docs/en/development.md
Test: tests/integration/update/test_documentation.py

## R43: Managed Makefiles; local installation only in the marketplace

Status: confirmed
Acceptance: The `Makefile` of a plugin and of a marketplace is a synced file per kind; own targets and variables belong into `CUSTOM.mk`, which the Makefile includes when present and which is created once. Both have `sync`, `check`, `test` and `verify`, and the optional code-quality targets `lint`, `ruff`, `quality` and `quality-fix` (Ruff, variable `RUFF`), which none of the core targets depends on; a plugin adds `test-behavior`, `install-hooks` and `build-skeleton-hashes` (R47), a marketplace adds `install-local`. The local installation runs only in the marketplace: a plugin repository has no `install-local`, and its `scripts/plugin.py` only generates and checks its host metadata. The packaging of a plugin checkout lies in the marketplace's `scripts/plugin_payload.py` alone. The association of a plugin with its marketplace (R21) stays. An existing differing `Makefile` gets the per-file decision of `setup`.
Source: skills/_shared/templates/plugin/sync/Makefile
Source: skills/_shared/templates/marketplace/sync/Makefile
Source: skills/_shared/templates/plugin/sync/scripts/plugin.py
Source: skills/_shared/templates/marketplace/sync/scripts/plugin_payload.py
Source: skills/_shared/scripts/plugin_audit.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/distribution/test_plugin.py
Test: tests/contracts/test_makefile_targets.py

## R44: The CI workflow and the generic documents are managed

Status: confirmed
Acceptance: What is the same in every repository of a kind is synced, not created once: `.github/workflows/dm-verify.yml` (tests, host manifest or catalog check and `verify`, calling the Python scripts directly so that it does not depend on the Makefile), `docs/prerequisites.md` and `tests/README.md`. Own CI steps go into another file under `.github/workflows/`. What belongs to the repository stays seeded. A former `validate.yml` was never managed: the Manager neither changes nor removes it. The local development package holds every template, the workflow under `.github/` included, and an incomplete or inconsistent template set is reported with its own message.
Source: skills/_shared/templates/plugin/sync/.github/workflows/dm-verify.yml
Source: skills/_shared/templates/marketplace/sync/.github/workflows/dm-verify.yml
Source: skills/_shared/manifests/plugin.sync.json
Source: skills/_shared/templates/marketplace/sync/scripts/plugin_payload.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/integration/verify/test_standards.py
Test: tests/contracts/payload/test_payload_complete.py
Test: tests/integration/project_setup/test_sync_files.py
Test: tests/integration/project_setup/test_sync.py
Test: tests/contracts/verify/test_check_scripts.py

## R45: A file kept on purpose can be taken back

Status: confirmed
Acceptance: `status` lists the files with an accepted deviation under `kept` with the current source and local hash. When the person asks for one back, `setup` names the file, asks once and only after "Adopt template" replaces it by the template for exactly that pair, recording both hashes; no content or diff is shown (R12). A file without an open question and without an accepted deviation, or a changed pair, is refused with its own message, never as an unknown cause.
Source: skills/setup/scripts/state/syncing.py
Source: skills/setup/scripts/state/inspection.py
Source: skills/setup/flows/sync.md
Source: skills/setup/scripts/state/messages.py
Test: tests/integration/project_setup/test_take_back.py

## R46: The documentation explains the shared files

Status: confirmed
Acceptance: Every plugin has the page `docs/<lang>/files.md` "Shared files" (German and English), linked in the navigation of every documentation page. It is a generated page (R34): the explanation of synced and seed files, the introduction of each tree and the footer are the same in every repository; the trees of the synced and seed files of a plugin and of a marketplace come from what the Manager delivers (hash files and seed folders).
Source: skills/_shared/scripts/documentation.py
Source: skills/_shared/scripts/verify/docs.py
Source: skills/_shared/templates/documentation/plugin/docs/de/files.md
Test: tests/contracts/shared_files/test_shared_files_page.py
Test: tests/integration/update/test_shared_files_page.py

## R47: verify checks the hash files of sync templates

Status: confirmed
Acceptance: A plugin that keeps files in sync for others uses the structure `skills/<skill>/templates/<kind>/sync/` with the hash file `skills/<skill>/manifests/<kind>.sync.json`. Every plugin receives the tools as synced scripts: `scripts/build_hashes.py` (`make build-skeleton-hashes`) builds the hash files and `scripts/verify/hashes.py` fails when a file is missing in the hash file or in the folder, its hash or executable bit differs, a path is listed as file and as removed, the format is not canonical or the hash file is missing. The build writes the hash files only when every one of them can be built, takes back what it wrote when a write fails and keeps the file mode of an existing hash file (a new one gets the usual mode of the machine). A plugin without such a structure is not affected.
Source: skills/_shared/scripts/verify/hashes.py
Source: scripts/build_hashes.py
Test: tests/integration/verify/test_ci_checks.py
Test: tests/contracts/verify/test_check_scripts.py
Test: tests/unit/skeleton_hashes/test_skeleton_hashes.py

## R48: The developer pages describe commands and CI

Status: confirmed
Acceptance: The development page of each kind (German and English) has a section on the `make` commands with their purpose and variables and a section on `dm-verify.yml` with every step and when it fails, and says where own commands and own CI steps belong. A test compares both sections with the managed Makefile and workflow of the kind, so a new or removed target, variable or step fails until the pages follow; the variable `PYTHON` (the interpreter, overridable on the command line) is the one variable the pages do not list and the test does not compare. Own commands of a repository are not listed there.
Source: skills/_shared/templates/documentation/plugin/docs/de/development.md
Source: skills/_shared/templates/documentation/marketplace/docs/de/development.md
Test: tests/contracts/shared_files/test_development_page.py

## R50: setup asks before the skeleton flow writes and lists what it wrote

Status: confirmed
Acceptance: When the skeleton flow is about to write, `status` returns a finished question that names every file with what happens to it (create, change, delete) and asks whether it may write; the flow shows it unchanged, with no text before it, and runs `setup` only after an explicit yes. The whole question, every file line included, is the text of the question itself, because a dialog may be all the person sees. This includes untouched copies that are updated without a per-file decision. On no, nothing is written. After writing, the helper returns the finished list of updated, created and removed files (also after adopting or deleting by a sync decision); the final answer shows these lists unchanged, above the ready line, instead of a sentence. The bookkeeping file of setup itself is never asked about or listed; when it is all a run would write, `status` returns no question and the flow writes directly. Questions per deviating file stay as they are. Both texts exist in German and English. The same holds for the generators `create` and `associate`: a call that only asks writes nothing and answers with the question that names every file the call would write, also in the marketplace repository; the flow runs the writing call only after an explicit yes and shows the list of what was written. A file a generator creates gets the usual file mode of the machine, and a changed file keeps its own. These questions are the case of R56 in which the order does not reveal which files a script changes.
Source: skills/setup/scripts/state/messages.py
Source: skills/setup/scripts/state/reporting.py
Source: skills/setup/scripts/state/syncing.py
Source: skills/setup/flows/skeleton.md
Source: skills/setup/flows/entry.md
Source: skills/_shared/scripts/workflows.py
Source: skills/setup/flows/configure.md
Source: skills/setup/flows/marketplace.md
Source: skills/setup/flows/associate.md
Test: tests/integration/project_setup/test_write_request.py
Test: tests/integration/plugin_create/test_generator_question.py

## R51: One script per check, called alike by make, CI and pre-commit

Status: confirmed
Acceptance: The checks of a repository are separate scripts in `scripts/verify/`: `structure.py`, `standards.py`, `docs.py` and for a plugin also `conventions.py` and `hashes.py`; `scope.py` collects the review evidence (`REVIEW=1`). Each runs alone, writes nothing and reports its own result. `make verify`, `dm-verify.yml` and (plugin) the pre-commit hook call exactly the same scripts, which a test compares; the verify skill runs the same ones, except that for the standards check it calls the Manager's own entry `standards_check.py` (the same check logic, with the hashes of the Manager's manifests instead of the lock of the repository). Untouched copies of the former single check scripts are deleted by setup.
Source: skills/_shared/scripts/verify/structure.py
Source: skills/_shared/templates/plugin/sync/Makefile
Source: skills/_shared/templates/plugin/sync/githooks/pre-commit
Test: tests/contracts/verify/test_check_scripts.py
Test: tests/integration/verify/test_check_runs.py
Test: tests/integration/project_setup/test_removal.py

## R52: Each skill loads its own rules, and instructions name only existing scripts

Status: confirmed
Acceptance: `skills/_shared/WORKFLOWS.md` holds only what every action shares. The rules of `modify` and `verify` stand in their `SKILL.md`, those of `docs` in `skills/docs/references/workflow.md`, so a skill does not load the rules of another one. Repository layout and distribution are a reference read only when needed. Every Python script an instruction or reference file names exists, checked by a test. Every `SKILL.md` of the Manager has the title ``# <skill> (`/plugin-manager:<skill>`)`` and the sections Read first, Start, Steps, Boundaries and Messages in this order.
Source: skills/_shared/WORKFLOWS.md
Source: skills/docs/references/workflow.md
Source: skills/modify/SKILL.md
Source: skills/verify/SKILL.md
Test: tests/contracts/test_instruction_references.py
Test: tests/contracts/test_skill_layout.py

## R53: docs creates structure and reports, it writes no texts

Status: confirmed
Acceptance: The docs skill selects the languages, runs the helper, which writes the generated pages anew and creates missing hand-written pages, validates and reports what is still to be written. It never writes or changes text of a person, never asks for a missing fact (the page states it as open, the report names it) and treats every finding as a warning (R37). One command does it and returns the finished answer: the pages rewritten and created, the sections still to be written, missing facts, every other warning, then one status line; no warning is dropped except the repetition in `skills.md` of what is listed as open on a skill page; the status line is `<Kind> <name> docs: complete` or the number of warnings; the whole answer, warning texts included, is in the operator language (the check itself reports in English, as in CI); with nothing to report only that line, without a summary card.
Source: skills/docs/SKILL.md
Source: skills/docs/references/workflow.md
Source: skills/_shared/scripts/documentation.py
Source: skills/_shared/messages/plugin/de.json
Source: skills/_shared/messages/plugin/en.json
Test: tests/integration/verify/test_ci_checks.py
Test: tests/integration/update/test_docs_result.py
Test: tests/integration/plugin_create/test_generated_texts.py

## R54: The documentation of a marketplace

Status: confirmed
Acceptance: A marketplace has the start page, Installation, Concepts and Development, linked in this navigation on every page; it has no page per plugin, no plugin list page, no page about skills and none about shared files (a page `skills.md` or `files.md` in a marketplace is reported as a former page). The start page is written by hand: a free introduction and a section Plugins with one `### <plugin>` entry (display name) per listed plugin linking the README of its repository; there is no quick start. A newly created marketplace receives it once in this structure (German and English) together with a neutral icon, and with it the generated pages Installation, Concepts and Development in German and English, so the start page has no dead link; the documentation languages are recorded, existing settings and pages are kept. Installation is generated and only adds, updates and removes the marketplace, saying that adding it installs no plugin; Concepts is the same page as in a plugin; Development is generated and explains how plugins are connected and how the local installation with make works.
Source: skills/_shared/templates/documentation/marketplace/docs/de/installation.md
Source: skills/_shared/templates/documentation/marketplace/docs/de/development.md
Source: skills/_shared/scripts/verify/docs.py
Source: skills/_shared/scripts/workflows.py
Source: skills/_shared/messages/plugin/de.json
Source: skills/_shared/messages/plugin/en.json
Test: tests/integration/update/test_marketplace_docs.py
Test: tests/integration/marketplace_create/test_workflows.py
Test: tests/integration/plugin_create/test_generated_texts.py

## R55: Fixed questions and terms

Status: confirmed
Acceptance: The fixed questions of the skills stand once, in German and English, in the message files of R30 (`questions` in `plugin/<language>.json`, the bilingual language question in `plugin/neutral.json`); `setup_state.py questions` returns them write-free in the saved operator language, and the flows show question and choices unchanged, replacing only the placeholders. The one exception is `modify` for a marketplace, which offers only the choices name and display name of the question `change` and never the description. The first language question is bilingual. `modify` asks before writing with the same file list as the generators and lists what it wrote. `review` asks four fixed questions (`review_cost`, `review_start`, `review_apply`, `review_tests`); the question for an open finding is worded from the finding and is the only one of its fixed set that is not fixed. Free fact questions (the folder of the target, a license identifier or file, the path of another marketplace folder, the unresolved questions about `SCOPE.md`) are not catalogue questions: they ask only for the missing fact. The skill pages show the same wording, which a test compares. For people the terms are: publisher (Herausgeber), technical name, display name, marketplace folder, shared file, template, operator language, documentation languages.
Source: skills/setup/scripts/state/questions.py
Source: skills/_shared/messages/plugin/de.json
Source: skills/_shared/messages/plugin/en.json
Source: skills/_shared/messages/plugin/neutral.json
Source: skills/setup/scripts/state/cli.py
Source: skills/modify/scripts/modify.py
Source: skills/modify/SKILL.md
Source: skills/setup/flows/configure.md
Test: tests/contracts/test_questions.py
Test: tests/integration/project_setup/test_questions.py
Test: tests/integration/modify/test_modify.py

## R56: When a skill asks before it writes

Status: confirmed
Acceptance: The skill standard delivered to every plugin states when a skill asks before it writes (`skills.md`, "Boundaries as structure"). The Manager's own questions before writing (R50, modify) are the case of a script that changes files the order does not make evident.
Source: skills/_shared/templates/plugin/sync/docs/standards/skills.md
Test: tests/contracts/verify/test_standards.py

## R57: What the test layers hold

Status: confirmed
Acceptance: The testing standard delivered to every plugin separates the test layers by what is checked and with what (`testing.md`, "Structure" and "Rules"); native and model tests stay outside `make test`.
Source: skills/_shared/templates/plugin/sync/docs/standards/testing.md
Source: skills/_shared/templates/plugin/sync/scripts/run_tests.py
Test: tests/contracts/verify/test_standards.py
Test: tests/integration/distribution/test_run_tests_layers.py

## R58: Every call names plugin and skill

Status: confirmed
Acceptance: The generated documentation pages name every call of a skill with plugin and skill together, in both host forms, as `messages.md` and `skills.md` state it, also for a plugin with a single skill.
Source: skills/_shared/scripts/documentation.py
Source: skills/_shared/templates/plugin/sync/docs/standards/skills.md
Test: tests/integration/verify/test_standards.py
Test: tests/contracts/shared_files/test_development_page.py
Test: tests/contracts/shared_files/test_shared_files_page.py

## R59: One safeguarded way to call a model

Status: confirmed
Acceptance: Every plugin receives `tests/behavior/model_call.py` as a managed file, the only place that starts a model; `run_cases.py` and every runner of a plugin call it. It meets the section "Sign-in and safeguards of a model call" of `testing.md` and takes no free host options.
Source: skills/_shared/templates/plugin/sync/tests/behavior/model_call.py
Source: skills/_shared/templates/plugin/sync/docs/standards/testing.md
Source: skills/_shared/manifests/plugin.sync.json
Test: tests/unit/behavior/test_model_call.py
Test: tests/integration/project_setup/test_manifest.py
Test: tests/contracts/test_model_call_only.py

## R60: Skill review compares a repository against its scope

Status: confirmed
Acceptance: `/plugin-manager:review` reviews one repository that the person names or that is the current project, never the installation of the running Manager. It first compares, then resolves (R64). The comparison writes nothing and runs no code or test of the target; the skill never commits, pushes, publishes or installs. A review is no product acceptance.

It reads `status` first, reports a pending setup or sync and continues. It runs the structural checks and the evidence helper of R51 and compares:
1. `SCOPE.md` against itself: requirements that contradict each other, a non-goal or a withdrawn id.
2. `SCOPE.md` against source and tests, per confirmed requirement: supported_by_source, contradicted, missing_evidence or not_assessed; a missing assertion for an acceptance criterion is a test gap.
3. `SCOPE.md`, source and texts against the managed standards (plugin), and `CUSTOM.AGENTS.md` weakening a rule.
4. Skill, flow, reference and command texts against the scripts they describe.
5. User and developer documentation (`README.md`, `docs/`) against `SCOPE.md` and source.
6. Defects seen in the read source that no requirement covers, reported separately and never as a contradiction of the target.
A full check covers all public texts, pages, sources and tests and every further public file except `SCOPE.md`, not only the `Source:` and `Test:` lines; private and ignored files stay excluded; the inventory also leaves out the fictional fixtures (every path part `fixtures` at any depth), every path part `candidate`, `jobs`, `runs`, `node_modules` and `__pycache__`, the file names `state.md` and `profile.md`, and every path part with a leading dot except the root entries `.github`, `.gitignore` and `.gitattributes`. A check of only the changes is R66.
Source: skills/review/SKILL.md
Source: skills/_shared/references/scope-review.md
Source: skills/_shared/scripts/verify/scope.py
Test: tests/contracts/test_skill_set.py
Test: tests/integration/verify/test_scope_evidence.py
Test: tests/integration/project_setup/test_gate.py

## R61: Locations and plugin name come in as one explicit context

Status: confirmed
Acceptance: In the shipped runtime under `skills/` (development tools and tests under `scripts/` and `tests/` are exempt) no script reads its own location: only the entry files (the command-line entries of the skills and of the shared scripts, and the package `skills/_shared/scripts/verify/__init__.py` that loads the check scripts) do, and they hand it on. The places a script reads its data from (templates, manifests, message texts, the root of the running Manager) and the name of the running plugin come in as one explicit context that has no default value anywhere; the shipped command lines have no option for it, and code callers, tests included, pass their own fictional data. Behavior and messages stay the same. The installation of the running Manager stays rejected as a target, and a test shows it. The managed `messages_base.py` and `coding.md` follow the same rule and are delivered byte-identical to every plugin (R30, R27). A contract test fails when a runtime module outside the entry files reads `__file__` or gives the context a default.
Source: skills/_shared/scripts/runtime_context.py
Source: skills/_shared/scripts/messages_base.py
Source: skills/_shared/templates/plugin/sync/skills/_shared/scripts/messages_base.py
Source: skills/_shared/templates/plugin/sync/docs/standards/coding.md
Source: skills/setup/scripts/state/context.py
Test: tests/contracts/test_context_resolution.py
Test: tests/unit/context/test_resolve.py
Test: tests/integration/project_setup/test_setup.py
Test: tests/unit/messages/test_messages_base.py

## R62: The review report states its depth and its findings

Status: confirmed
Acceptance: The report states its depth: how many of the confirmed requirements were checked against source and tests, with the unchecked ones named; only a run that checked all of them is called complete, and a partial run without findings says that it found none among the checked parts. A check of the changes names its base state and is never called complete (R66). A large repository is reviewed in parts (groups of requirements by skill or topic): the person may name the groups, otherwise the review works through all of them one after another without asking in between, keeps the result and counts of each part and reports once at the end, with one list of the clear findings of all groups before the open ones are asked. Each finding names expected and observed behavior, file and line (a finding about something that has no file, such as a missing file or a missing test, may carry no evidence; it then states what is missing), a proposed change and its size (S, M, L); the report ends with a suggested order and with what was not read.
Source: skills/review/SKILL.md
Source: skills/_shared/references/scope-review.md
Source: skills/_shared/scripts/review_report.py
Test: tests/unit/review/test_review_report.py
Test: tests/integration/review/test_review_report.py
Test: tests/unit/behavior/test_review_cases.py
Test: tests/contracts/test_review_report_texts.py

## R63: Every finding of the review is checked again independently

Status: confirmed
Acceptance: Every finding is checked again independently before it is reported. At the start of the run the skill asks once whether one helper agent per group may check the findings (it costs extra); without a yes, or without agents, it checks one after another with the same independence. After the comparison it judges every finding again, one checker per group, from the cited places and the requirement or standard alone and never from the title, observation, proposal or conclusion of the comparison: confirmed, refuted or unclear, each with its reason. A new finding without such a verdict is not stored. The report shows only confirmed and unclear findings and states the number of refuted ones.
Source: skills/review/SKILL.md
Source: skills/_shared/references/scope-review.md
Source: skills/_shared/scripts/review_report.py
Test: tests/contracts/test_review_report_texts.py
Test: tests/unit/review/test_review_report.py
Test: tests/unit/behavior/test_review_cases.py

## R64: The review resolves findings only on the person's yes or answer

Status: confirmed
Acceptance: After the report the skill sorts every finding into one of two groups and says which is which:
- Clear: one side is plainly authoritative (a confirmed requirement or a managed standard), the change follows from it and loses no content of the person. The skill names the findings and the files and, after one yes for this list, changes them itself.
- Open: the skill is unsure which side is right, `SCOPE.md` would change, requirements contradict each other, behavior a person relies on would change or own content would be lost. The skill asks one question at a time, with the choices, their effects and its recommendation, and changes exactly what the answer names. It never decides such a finding itself and never invents a requirement; without an answer the finding stays open. Open questions are asked at the end, after all changes.
The resolution works on the confirmed findings: clear findings in files that are not managed after the one yes of the list; managed files and scripts only on the person's explicit development order; `SCOPE.md` only on such an answer, never so that code merely passes. A change that is the task of another skill (`setup`, `docs`, `modify`) is not made here: the skill names that skill. Writing starts only on a repository that `status` reports as ready. Before the first write the skill states which files already have uncommitted changes; it preserves them. After the changes it compares the touched findings and their neighbors again and ends with what is resolved, what is open and why, and the changed files. A finding counts as resolved only after this second comparison, and only then is it recorded as fixed or decided. Tests of the target run only on the person's separate yes; without a run, changed code is reported as not tested.
Source: skills/review/SKILL.md
Source: skills/_shared/references/scope-review.md
Test: tests/contracts/test_skill_set.py
Test: tests/integration/project_setup/test_gate.py
Test: tests/unit/behavior/test_review_cases.py

## R65: The review stores its report outside Git and carries findings over

Status: confirmed
Acceptance: Where the ignore rule of R10 is effective (the exact line `/.project/review/` stands in the `.gitignore` of the repository; a later negation, a global ignore rule and files that are already tracked are not evaluated), the skill saves the report in the folder `.project/review/` of the reviewed repository, never in a committed file; otherwise it stops and names `setup`. The report is only ever written into `.project/review/`; other files are never touched by it. A review without any finding is stored too, with an empty list of findings, so that the next check of the changes starts from it. Every finding keeps a status (open, confirmed, refuted, fixed, decided by the person), and refuted findings are stored with their reason. Its number belongs to this one finding in all reports of the folder and is never given to another finding. A report of another format than the current one is refused with its path and never read, migrated or overwritten. A later review does not report a refuted finding again while its cited files are unchanged, lists an earlier confirmed or open finding again under its number while its cited files are unchanged, and does not list a fixed or decided one. A finding listed again keeps its status; a fixed, decided or unchanged refuted finding is never lowered, and a confirmed finding stays confirmed while its cited files are unchanged. An open finding may be judged again, and so may a confirmed or refuted one whose cited files changed. A draft that gives a stored number to another finding is refused with a message code.
Source: skills/_shared/scripts/review_report.py
Source: skills/_shared/references/scope-review.md
Test: tests/unit/review/test_review_report.py
Test: tests/integration/review/test_review_report.py
Test: tests/contracts/test_review_report_texts.py

## R66: The review checks only the changes unless everything is asked for

Status: confirmed
Acceptance: `/plugin-manager:review` checks either only what changed since a base state or the whole repository. The person says which in words ("check everything", "only the changes"); without such a statement it checks only the changes as soon as a usable base state exists, and everything otherwise. No call argument and no further fixed question selects it (R23, R55).

The base state is the commit that the newest stored report names (R65), together with every uncommitted change of the working tree. Without a stored report, with a report that names no commit, with a commit that is not available in the local repository, or without Git, the whole repository is checked.

A check of the changes covers the files that changed since the base state (every changed file except the path parts `.git`, `.project`, `.idea` and `__pycache__`; this set is wider than the inventory of R60, which also leaves out further paths), the requirements whose `Source:` or `Test:` lines name one of them or whose section changed, the files those requirements name, and the files cited by findings that are stale (R65). A changed file that no requirement names is compared only with the managed standards. The set is derived without a model, is stated in the report and is taken over unchanged.

The whole repository is checked when a managed standard, `AGENTS.md`, a synced file or a rule of the review itself has changed, when the base state is not usable or when the person asks for it, in particular before a publication. The report names the reason.

The report of a check of the changes names its base state and the full check it continues, counts the checked and the not checked requirements of the changed set, is never called complete and, without findings, says that none were found among the changes. Findings of earlier reports stay listed under their numbers (R65). The stored report names its mode, its base state, the files and requirements of the changed set, the hashes of those files and the reasons of a full check, so that a later check and a hook can read it.
Source: skills/review/SKILL.md
Source: skills/_shared/references/scope-review.md
Source: skills/_shared/scripts/review_delta.py
Source: skills/_shared/scripts/review_report.py
Source: skills/_shared/messages/plugin/de.json
Source: skills/_shared/messages/plugin/en.json
Test: tests/unit/review/test_review_delta.py
Test: tests/integration/review/test_review_delta.py
Test: tests/unit/behavior/test_review_cases.py
Test: tests/unit/review/test_review_report.py
Test: tests/integration/review/test_review_report.py
Test: tests/contracts/test_review_report_texts.py

## R67: A push needs a covering review, no confirmed findings and passing checks

Status: confirmed
Acceptance: Every plugin receives the managed, executable hook `githooks/pre-push`, which the person activates like the hook of R33 with `make install-hooks`; a marketplace receives none. Before a push the hook examines the state that is pushed, exported from Git and not taken from the working copy, and stops the push with the finished message of R25 and R26 (a message code, in the language of R26) when one of these holds: the repository has no stored review (R65); no stored review covers the pushed commit, that is a full review of the same tree (a review of mode full counts, whether it checked all requirements or only some; the gate does not read the count of checked requirements), or an unbroken chain of reviews of the changes (R66) down to a full review whose last member checked the same tree and the content of its changed files; the newest state of a finding of the stored reviews is confirmed and the finding cites a file of this push or no file; the checks of R51 and the metadata check of the plugin fail for the pushed state; a stored review has another format than the current one (R65), which the message names by its path; a `.gitattributes` of the pushed commit (or of the clone) sets `export-ignore` or `export-subst`, so that the checked state could differ from the pushed one, which the message names by its path; Git cannot deliver the pushed state. The message for a missing review and for a confirmed finding says that after committing changed files the review runs again before the push. Open findings that cite a file of the push are named and never stop it. A push that only deletes refs, or that brings no new commit, passes. The hook starts no model and runs no tests (the tests run in CI, R44), writes nothing into the repository and never changes the working copy. `git push --no-verify` skips it; the CI workflow of R44 is the second line, and a review is no part of it.
Source: skills/_shared/templates/plugin/sync/scripts/push_gate.py
Source: skills/_shared/templates/plugin/sync/skills/_shared/messages/base/de.json
Source: skills/_shared/templates/plugin/sync/skills/_shared/messages/base/en.json
Source: skills/_shared/templates/plugin/sync/Makefile
Test: tests/unit/push_gate/test_push_gate.py
Test: tests/integration/push_gate/test_push_gate.py
Test: tests/contracts/test_push_gate.py

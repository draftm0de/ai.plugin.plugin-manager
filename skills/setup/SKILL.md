---
name: setup
description: Brings an explicitly selected plugin or marketplace repository into the configured state and keeps it up to date; may be called repeatedly. A managed file that was edited or kept is replaced only by the person's explicit adopt decision.
---

# setup (`/plugin-manager:setup`)

The state-guided skill of the Plugin Manager: it brings a repository into the configured state and keeps it up to date.

## Read first

- First look at the selected folder. Without the folder `.project/plugins/plugin-manager/`: with a `plugin.json` at its root follow only `flows/existing.md`, without one only `flows/new.md`.
- With that folder (a repository configured earlier) follow `flows/entry.md` with `plugin = plugin-manager` (the helper takes the name of the running plugin from its `plugin.json`; no call passes it).
- The rules every action shares are in `../_shared/WORKFLOWS.md`. Specialised actions stay in their own skills.
- Helper: `scripts/setup_state.py`.
- Language rules: `../_shared/references/operator-language.md`, which applies only where it does not conflict with the entry flow. Precedence: the entry's read-only rule and flow order win. In particular its direct `--set` before continuing does not apply here; the explicit change goes through `flows/change-language.md`.
- Resolve paths from this loaded SKILL.md; never search host caches.

## Start

No gate: `setup` is the skill that opens the gate of the others. The status answer decides which flow runs; right after the language is saved the entry checks that the folder is a Git repository with a GitHub address (both kinds):

| Flow | For |
| --- | --- |
| `flows/new.md` | an empty repository: a new plugin or marketplace |
| `flows/existing.md` | an existing plugin the Manager never configured |
| `flows/language.md` | the missing operator language |
| `flows/configure.md`, `flows/marketplace.md` | plugin or marketplace configuration |
| `flows/skeleton.md` | missing or outdated shared files |
| `flows/sync.md` | a decision about a differing file |
| `flows/associate.md` | only on request: the one marketplace of a plugin |
| `flows/change-language.md` | only on request: the explicit change of the saved operator language |

## Steps

### Kinds and configuration

- The kinds are `plugin` (a plugin repository) and `marketplace` (a marketplace checkout); the configuration flow asks which one first.
- Configuration is two steps: the existing generator and then `record`, which writes the configuration evidence only after that success.
- The plugin generator answers with `action`, `changed`, `checks` and prose `next`, but no `ok`; success means exit 0 **and** `checks.status == "passed"`. The marketplace generator answers with `action`, `changed` and `published` and no `checks`; for it success means exit 0 (`flows/marketplace.md`).
- A plugin configuration failure is a non-zero exit or `checks.status` other than `passed`, for example `needs_attention`: write the `attention_message` of the answer unchanged and stop.

### Writing shared files

- Before the skeleton flow writes, ask with the whole `write_request` of the status answer as the question text, file lines included, with no text before the question; after writing, show each `result_message` (R50).
- Both are complete texts shown unchanged, not retold under the message layout.
- Run helper commands as plain single commands.
- A request to take back a file that was kept on purpose goes to `flows/sync.md`, section "Taking a kept file back" (R45).

### Marketplace association

- A request to set, change or move the marketplace of a plugin ("change the marketplace association") goes after the language gate directly to `flows/associate.md`; it needs the configuration evidence of the kind `plugin`.
- A plugin belongs to exactly one marketplace (R21): the status answer reports `association` (`marketplace`, `path`, `state`) as a read-only hint for a plugin, never as a gate for `ready`.
- A missing local path (`path_missing`, for example on a fresh clone) is only mentioned when installation, publication or association is asked for.

### Operator language change

- A request to change the saved operator language goes after the language gate directly to `flows/change-language.md`. Writing in another language is no such request, and the language of a call that names another one never replaces the saved one.

### Ready

On `ready` output only (after any `result_message`) the ready line `<Kind> <name> Status: fully configured` (German `<Kind> <name> Status: vollständig konfiguriert`) with no remark, exactly once and without a closing-summary or next-step card, and wait. `<Kind>` is `Plugin` or `Marketplace` from the field `state`, `<name>` the field `plugin` of the status answer, the configured repository.

## Boundaries

- Never the installed Manager or unrelated projects as target.
- Configuration uses the existing `create --kind plugin` generator with its documented prerequisites (it reads Git metadata); the entry adds no Git mutation or network action.
- This does not alter docs, verify, publish or `create --kind plugin`.

### Files this skill manages

| File | Content |
| --- | --- |
| `.project/plugins/plugin-manager/config.json` | configuration evidence, schema_version 2 with the mandatory `marketplace` identity of a plugin; written by `record` and, when the marketplace changes, by `associate` |
| `.project/plugins/plugin-manager/local.json` | Git-ignored path of the one marketplace checkout; written only by the plugin generator and `associate` |
| `.project/plugins/plugin-manager/skeleton.json` | skeleton evidence, schema_version 2 |

The plugin skeleton is the sync list `../_shared/manifests/plugin.sync.json`, the marketplace skeleton `../_shared/manifests/marketplace.sync.json`.

## Messages

Messages to the person (failures, stops, results) follow `../_shared/references/messages.md` and the standard it names. A command that fails prints the finished message on stderr and ends with exit 1; write that text unchanged. Only `status` (a conflict) and `gate` (a closed gate) answer with the same text in `message`.

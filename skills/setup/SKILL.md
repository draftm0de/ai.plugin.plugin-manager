---
name: setup
description: Creates a new plugin or marketplace in an empty repository, or adds the missing basic files to an existing plugin. Replaces nothing you wrote; may be called repeatedly.
---

# setup (`/plugin-manager:setup`)

Creates a new plugin or marketplace, or adds to an existing plugin what is missing.

## Read first

- First look at the selected folder, then follow only the flow of its row in the table below.
- The rules every action shares are in `../_shared/WORKFLOWS.md`. Specialised actions stay in their own skills.
- Helper: `scripts/setup_state.py` for the operator language and the fixed wording of questions.
- Language rules: `../_shared/references/operator-language.md`. The explicit change of a saved language goes through `flows/change-language.md`.
- Resolve paths from this loaded SKILL.md; never search host caches.

## Start

| Folder | Flow |
| --- | --- |
| a `plugin.json` at its root | `flows/existing.md` |
| a `marketplace.json`, no `plugin.json` | nothing to add: say so in one sentence in the operator language, write nothing and stop |
| neither of both | `flows/new.md` |

`flows/language.md` runs inside these flows while no operator language is saved. On request only: `flows/change-language.md`. A request to change the saved operator language goes directly there; writing in another language is no such request.

## Steps

They stand in the flow of the row.

## Boundaries

- Never the installed Manager or unrelated projects as target.
- Never commit, push, install or publish.
- This does not alter docs or verify.

## Messages

Messages to the person (failures, stops, results) follow `../_shared/references/messages.md` and the standard it names. A command that fails prints the finished message on stderr and ends with exit 1; write that text unchanged.

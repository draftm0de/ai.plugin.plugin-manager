---
name: skill
description: Add a new skill to your plugin repository, or change the description of an existing one. Does not write what a skill does, and changes nothing else about the plugin.
---

# skill (`/plugin-manager:skill`)

Adds a skill to the person's plugin repository or changes the description of one.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares; the rules of this action are here.
- `../_shared/references/operator-language.md` for the language of everything the person reads, with the plugin repository as the project.
- `../_shared/references/style.md` for how to talk with the person: language, questions, approvals, reports.

## Start

No gate: the helper checks the folder itself. This skill works only in a plugin repository; in a marketplace or any other folder it asks nothing. The target is the current folder or the path the person gave, never this plugin installation. First run `python3 -B "scripts/skill.py" list --root "<folder>" --message-language <language of the person's text>` (writes nothing); it names every skill with its description and whether it refers to the communication standard (`refers_to_standard`), so read no skill file. When it fails, write its message unchanged and stop. Then resolve the operator language.

Take the fixed questions from `python3 -B "../setup/scripts/setup_state.py" questions --target "<folder>"` and add no sentence of your own to them.

- Call without a request: ask `skill_task` as chat text: the question, its choices as a numbered list, and below the second choice, indented, one line per skill. Then wait.
- Call with a request: no menu; go to the matching action. The call is the order: ask only for what is missing and invent nothing.

## Steps

### New skill

1. It needs a name (`skill_name`) and a description in one sentence (`skill_description`).
2. Run `python3 -B "scripts/skill.py" add --root "<folder>" --name "<name>" --description "<sentence>" --message-language <language>` and write its `result_message` unchanged. Do not write what the new skill does.

### Change a description

1. Choose the skill (`skill_choose`, with the names from `list`), unless the person named it.
2. Show its current description and propose the new text; use the person's wording when they gave it.
3. Run `python3 -B "scripts/skill.py" describe --root "<folder>" --name "<name>" --description "<text>" --dry-run --message-language <language>`. When `write_request` is null, nothing would change: say so and stop. Otherwise show the new text, then the whole `write_request` unchanged as the question (choices as in `write`), and wait for an explicit yes.
4. On no, write `write_declined` and stop. On yes, run the same call without `--dry-run` and write its `result_message` unchanged. Change nothing else.

### Bring a skill to the standard

Only on request, for one skill; the list shows which skills do not refer to the standard yet (`refers_to_standard` false). Nothing is written without the dry run and an explicit yes.

1. Choose the skill (`skill_choose`, with the names from `list`), unless the person named it.
2. Run `python3 -B "scripts/skill.py" standard --root "<folder>" --name "<name>" --dry-run --message-language <language>`. When `write_request` is null, nothing would change: say so and stop. Otherwise show the whole `write_request` unchanged as the question (choices as in `write`), and wait for an explicit yes.
3. On no, write `write_declined` and stop. On yes, run the same call without `--dry-run` and write its `result_message` unchanged. Change nothing else; the helper only adds the line that names the standard and the standard file when the plugin lacks it, and never replaces an existing standard file.

## Boundaries

Never commit, push, install or publish. Write only through the helper.

## Messages

Messages to the person (failures, stops, results) follow `../_shared/references/messages.md` and the standard it names.

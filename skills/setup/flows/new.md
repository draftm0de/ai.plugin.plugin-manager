# Flow: a new plugin or marketplace

Used when the selected folder has neither a `plugin.json` nor a `marketplace.json`.

All questions and block introductions have the fixed wording of `python3 -B "<helper>" questions --target "<folder>"`. Ask one question at a time, take what the person already said and invent nothing. A block starts with its introduction (`intro_…`): write it unchanged, in the same message as the first question of the block and above it; with the host's question tool it goes into the question text. An introduction is no question of its own: wait for no answer to it.

1. Operator language: use the one saved in the project. Without one, follow `language.md` with the helper `scripts/setup_state.py`.
2. Before asking anything else: `python3 -B "../scripts/create.py" check --root "<folder>" --message-language <operator language>`. On a failure write its message unchanged and stop.
3. Ask `kind`.

## Plugin

Collect the three blocks first, then write.

4. Block plugin, `intro_plugin`: ask `name` ({suggestion}: from the folder name), `display_name`, `publisher`, `description`, then `marketplace` ({folder}: a folder next to the repository that holds a `marketplace.json`; when the person has none, go on without it).
5. Block license, `intro_license`: the questions of step 3 of `existing.md`. Write nothing yet.
6. Block first skill, `intro_skill`: ask `first_skill`. On yes ask `skill_name`, `skill_description`; on no go on without a skill.
7. Run `python3 -B "../scripts/create.py" plugin --root "<folder>" --name <name> --display-name "<display name>" --publisher "<publisher>" [--skill <skill name> --skill-description "<sentence>"] [--description "<text>"] [--marketplace "<folder>"] --message-language <operator language>` and write its `result_message` unchanged. Leave out `--description` when the person left it open, and both skill options when they want the first skill later.
8. Unless the person decides the license later, run the license command of step 3 of `existing.md` with the answers of block 5.
9. Go on with steps 2 and 4 of `existing.md`.

## Marketplace

A marketplace has no skills: ask nothing about a skill here.

4. Block marketplace, `intro_marketplace`: ask `name`, `display_name`, `publisher`.
5. Run `python3 -B "../scripts/create.py" marketplace --root "<folder>" --name <name> --display-name "<display name>" --publisher "<publisher>" --message-language <operator language>` and write its `result_message` unchanged.

6. Go on with step 2 of `marketplace.md`.

On a failure follow `../../_shared/references/messages.md`. Nothing is committed or pushed.

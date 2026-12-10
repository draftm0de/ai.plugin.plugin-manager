# Flow: a new plugin or marketplace

Used when the selected folder has no folder `.project/plugins/plugin-manager/` and no `plugin.json`. Nothing else of this skill applies then: no status call, no configuration, no skeleton, no sync.

## A marketplace that is already there

With a `marketplace.json` there is nothing to add: say so in one sentence in the operator language, write nothing and stop.

## An empty repository

1. Operator language: use the one saved in the project. Without one, follow steps 1 to 3 of `language.md` with the helper `scripts/setup_state.py`.
2. Before asking anything else: `python3 -B "../scripts/create.py" check --root "<folder>" --message-language <operator language>`. On a failure write its message unchanged and stop.
3. Ask with the fixed wording of `python3 -B "<helper>" questions --target "<folder>"`, one question at a time, and invent nothing: `kind`. Take what the person already said.

### Plugin

4. Ask `name` ({suggestion}: from the folder name), `display_name`, `publisher`, `description`, then for the first skill `skill_name` and `skill_description`.
5. Ask `marketplace` ({folder}: a folder next to the repository that holds a `marketplace.json`). When the person has none, go on without it.
6. Run `python3 -B "../scripts/create.py" plugin --root "<folder>" --name <name> --display-name "<display name>" --publisher "<publisher>" --skill <skill name> --skill-description "<sentence>" [--description "<text>"] [--marketplace "<folder>"] --message-language <operator language>` and write its `result_message` unchanged. Leave out `--description` when the person left it open.
7. Go on with steps 2 to 4 of `existing.md`.

### Marketplace

4. Ask `name`, `display_name`, `publisher`.
5. Run `python3 -B "../scripts/create.py" marketplace --root "<folder>" --name <name> --display-name "<display name>" --publisher "<publisher>" --message-language <operator language>` and write its `result_message` unchanged.

On a failure follow `../../_shared/references/messages.md`. Nothing is committed or pushed.

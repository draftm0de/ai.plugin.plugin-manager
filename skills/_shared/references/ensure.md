# Prerequisites of a skill

Run before the skill works, from the folder of this file:

`python3 -B "../../_plugins/plugin-manager/ensure/ensure.py" --skill <skill> --target "<repository>" --message-language <operator language>`

- No output: everything is there. Go on with the skill and say nothing about it.
- A line `conflict <file> <targets>`: make could not combine what that Makefile says about these targets with the targets of the plugins, so it is not changed, with or without `--apply`. Tell the person in their language: the file, the targets, and what they can change before they call the skill again: give an own recipe for a target ending in a plugin's name (`check-plugin-manager`) another name, and write a `::` rule (`check::`) with a single colon. An own recipe for a shared target such as `check` is no conflict. Never edit the Makefile for them unasked. Go on with the other lines.
- Lines `create <path>`, `update <path>` or `section <path>`: nothing is written yet. Name these files to the person in their language and ask whether they may be created or changed. For `update` say that own changes in that file are lost; for `section` say that only the section of this plugin changes.
- Lines `standard-outdated <path>` or `standard-changed <path>`: the copy of `skills/_shared/references/style.md` differs from the delivered text. A plain `--apply` never writes it. Offer the replacement only in ONE separate question for that file alone, never bundled with the question about other files. Say that own changes in the file are lost and that the person may first ask to see the differences. Only after yes run the command with `--apply` and exactly `--only skills/_shared/references/style.md` (the exact path; a prefix such as `skills/_shared` never writes it).
- A line `standard-newer <path>`: the copy is newer than the delivered text, for example from a newer Plugin Manager. Tell the person so; it is not offered for replacement and is never replaced, not even with `--only`.
- Yes: run the same command with `--apply`, then go on with the skill.
- No, or no answer: stop and write nothing.
- A failure: write its message unchanged and stop.

## Modules on request

The modules `messages` and `ensure` (`skills/_plugins/plugin-manager/`) are not part of the default run: a plugin that does not hold them gets none and no question about them. Only on the explicit request to add them, run the `ensure.py` of the Plugin Manager installation with `--module messages` (or `--module ensure`, which brings `messages` too) added to the command above, first without and then with `--apply` (and `--only <exact path>` where the call is to be restricted). Only that `ensure.py` holds the module templates; the copy of another plugin refuses `--module`. Modules a plugin holds already are listed as `update` when they differ.

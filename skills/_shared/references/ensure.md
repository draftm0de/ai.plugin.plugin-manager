# Prerequisites of a skill

Run before the skill works, from the folder of this file:

`python3 -B "../../_plugins/plugin-manager/ensure/ensure.py" --skill <skill> --target "<repository>" --message-language <operator language>`

- No output: everything is there. Go on with the skill and say nothing about it.
- A line `conflict <file> <targets>`: make could not combine what that Makefile says about these targets with the targets of the plugins, so it is not changed, with or without `--apply`. Tell the person in their language: the file, the targets, and what they can change before they call the skill again: give an own recipe for a target ending in a plugin's name (`check-plugin-manager`) another name, and write a `::` rule (`check::`) with a single colon. An own recipe for a shared target such as `check` is no conflict. Never edit the Makefile for them unasked. Go on with the other lines.
- Lines `create <path>`, `update <path>` or `section <path>`: nothing is written yet. Name these files to the person in their language and ask whether they may be created or changed. For `update` say that own changes in that file are lost; for `section` say that only the section of this plugin changes.
- Yes: run the same command with `--apply`, then go on with the skill.
- No, or no answer: stop and write nothing.
- A failure: write its message unchanged and stop.

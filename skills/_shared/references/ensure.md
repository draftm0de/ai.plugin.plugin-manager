# Prerequisites of a skill

Run before the skill works, from the folder of this file:

`python3 -B "../../_plugins/plugin-manager/ensure/ensure.py" --skill <skill> --target "<repository>" --message-language <operator language>`

- No output: everything is there. Go on with the skill and say nothing about it.
- Lines `create <path>`, `update <path>` or `section <path>`: nothing is written yet. Name these files to the person in their language and ask whether they may be created or changed. For `update` say that own changes in that file are lost; for `section` say that only the section of this plugin changes.
- Yes: run the same command with `--apply`, then go on with the skill.
- No, or no answer: stop and write nothing.
- A failure: write its message unchanged and stop.

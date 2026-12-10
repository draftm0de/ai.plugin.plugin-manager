# Flow: a plugin the Manager never configured

Used when the selected folder has a `plugin.json` at its root and no folder `.project/plugins/plugin-manager/`. Nothing else of this skill applies then: no status call, no configuration, no skeleton, no sync, no Git check.

1. Operator language: use the one saved in the project. Without one, follow steps 1 to 3 of `language.md` with the helper `scripts/setup_state.py`.
2. Follow `../../_shared/references/ensure.md` with `--skill setup`.
3. License, only when `plugin.json` has no `license` and the folder has no `LICENSE`, `LICENSE.md` or `LICENSE.txt`. Ask with the fixed wording of `python3 -B "<helper>" questions --target "<folder>"`, one question at a time, and invent nothing:
   - `license`. To decide later: write nothing, say that the license is still open, go on.
   - MIT: `copyright_year` ({year}: the current year), then `rights_holder` ({publisher}: `author` → `name` in `plugin.json`; the publisher is not automatically the rights holder).
   - Another license: its identifier and the path of a file with its complete text, each as one text question.

   Then run `python3 -B "../../_shared/scripts/workflows.py" license --root "<folder>" --license <identifier> --message-language <operator language>`, for MIT with `--copyright-year` and `--copyright-holder`, otherwise with `--license-file`, and write its `result_message` unchanged.
4. Answer in the operator language with one or two sentences: the files written, or that nothing was missing. On a failure follow `../../_shared/references/messages.md`.

Existing files are never replaced here: of `AGENTS.md` only the section of this plugin is added or updated.

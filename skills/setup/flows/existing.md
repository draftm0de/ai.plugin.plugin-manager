# Flow: an existing plugin

Used when the selected folder has a `plugin.json` at its root.

1. Operator language: use the one saved in the project. Without one, follow `language.md` with the helper `scripts/setup_state.py`.
2. Block files: follow `../../_shared/references/ensure.md` with `--skill setup`. Before you ask about files, the introduction `intro_files` of `python3 -B "<helper>" questions --target "<folder>"` stands unchanged above your question, in the same message; with the host's question tool it goes into the question text.

   One exception for the rules in `.plugins/plugin-manager/rules/` and the make targets (`.plugins/plugin-manager/make.mk` with the folder `.plugins/plugin-manager/tools/`): what of these two does not exist yet, **and** only when no listed path lies below `skills/_plugins/plugin-manager/`, create without asking. Use the same command plus `--apply` and one `--only` per path to create: `--only .plugins/plugin-manager/rules` for the rules; `--only .plugins/plugin-manager/make.mk --only .plugins/plugin-manager/tools` for the make targets, and with them `--only Makefile` when it is listed as `create`. Then ask only about the other lines, if any. In every other case rules and make targets belong to the one question about all listed files; never offer them apart from the modules, because a rule may point to code of a module.
3. License, only when `plugin.json` has no `license` and the folder has no `LICENSE`, `LICENSE.md` or `LICENSE.txt`. Write the introduction `intro_license` above the first question, in the same message. Ask with the fixed wording of the same `questions` command, one question at a time, and invent nothing:
   - `license`. To decide later: write nothing, say that the license is still open, go on.
   - MIT: `copyright_year` ({year}: the current year), then `rights_holder` ({publisher}: `author` → `name` in `plugin.json`; the publisher is not automatically the rights holder).
   - Another license: its identifier and the path of a file with its complete text, each as one text question.

   Then run `python3 -B "../scripts/create.py" license --root "<folder>" --license <identifier> --message-language <operator language>`, for MIT with `--copyright-year` and `--copyright-holder`, otherwise with `--license-file`, and write its `result_message` unchanged.
4. Answer in the operator language with one or two sentences: the files written, or that nothing was missing. On a failure follow `../../_shared/references/messages.md`.

The files below `skills/_plugins/plugin-manager/`, `.plugins/plugin-manager/rules/` and `.plugins/plugin-manager/tools/`, and `.plugins/plugin-manager/make.mk`, belong to the Plugin Manager: an `update` replaces them. No other existing file is replaced here: of `AGENTS.md` and `Makefile` only the section of this plugin is added or updated.

# Flow: an existing marketplace

Used when the selected folder has a `marketplace.json` and no `plugin.json`. A marketplace gets make targets and the tools they run, and nothing a plugin needs for its skills.

1. Operator language: use the one saved in the project. Without one, follow `language.md` with the helper `scripts/setup_state.py`.
2. Block files: follow `../../_shared/references/ensure.md` with `--skill setup --variant marketplace`; the option belongs to every call of the command. Before you ask about files, the introduction `intro_files` of `python3 -B "<helper>" questions --target "<folder>"` stands unchanged above your question, in the same message; with the host's question tool it goes into the question text.

   One exception: when `.plugins/plugin-manager/make.mk` and the folder `.plugins/plugin-manager/tools/` do not exist yet, create them without asking. Use the same command plus `--apply` and `--only .plugins/plugin-manager/make.mk --only .plugins/plugin-manager/tools`, and with them `--only Makefile` when it is listed as `create`. Then ask only about the other lines, if any.
3. Answer in the operator language with one or two sentences: the files written, or that nothing was missing. On a failure follow `../../_shared/references/messages.md`.

The file `.plugins/plugin-manager/make.mk` and the folder `.plugins/plugin-manager/tools/` belong to the Plugin Manager: an `update` replaces them. No other existing file is replaced here: of a `Makefile` only the section of this plugin is added or updated.

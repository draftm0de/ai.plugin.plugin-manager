# Flow: a plugin the Manager never configured

Used when the selected folder has a `plugin.json` at its root and no folder `.project/plugins/plugin-manager/`. Nothing else of this skill applies then: no status call, no configuration, no skeleton, no sync, no Git check.

1. Operator language: use the one saved in the project. Without one, follow steps 1 to 3 of `language.md` with the helper `scripts/setup_state.py`.
2. Follow `../../_shared/references/ensure.md` with `--skill setup`.
3. Answer in the operator language with one or two sentences: the files written, or that nothing was missing. On a failure follow `../../_shared/references/messages.md`.

Existing files are never replaced here: of `AGENTS.md` only the section of this plugin is added or updated.

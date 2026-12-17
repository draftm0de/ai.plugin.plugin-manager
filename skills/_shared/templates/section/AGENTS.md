## Plugin Manager

- Add a skill to this plugin or change its description: `/{plugin}:skill` (Codex: `${plugin}:skill`).
- Bring the files the Plugin Manager needs up to date: `/{plugin}:setup` (Codex: `${plugin}:setup`).
- The runtime modules `messages` and `ensure` are optional. Add them only on request with the `ensure.py` of the Plugin Manager installation: `--skill setup --target "<plugin repository>" --module messages` (or `--module ensure`), first without and then with `--apply`; `--only <exact path>` restricts the call. A differing `skills/_shared/references/style.md` is replaced only with `--apply` and `--only skills/_shared/references/style.md`.
- Before writing code, read `.plugins/plugin-manager/rules/general.md` and, if there is one for the language you write, such as `python.md`, that file too.

# Working rules

- Never infer requirements from existing code. When requirements are missing or contradict each other, ask.
- Tests, downloads, model access, commit, push and publishing need the person's approval.
- Preserve edits that are not part of your task.

## This repository

- Runtime code lives under `skills/<skill>/`, code shared by several skills under `skills/_shared/`. What a plugin gets
  from another plugin lies under `skills/_plugins/<delivering plugin>/<area>/`. `scripts/` holds development tooling only.
- The `Makefile` holds the targets of this repository only. What every plugin repository needs stands in
  `skills/setup/templates/sync/.plugins/plugin-manager/make.mk`, with targets named `<method>-plugin-manager`; the tools
  it runs are copies of `skills/_shared/scripts/verify/` and the module `messages`.
- A marketplace gets its own set from `skills/setup/templates/marketplace/`: its `make.mk` stands there, its tools are
  copies of `skills/_shared/scripts/marketplace/` and the checks.
- Python 3.10+, standard library only.
- Write texts in German and English, never in code. Keep plugin texts and fixed questions in
  `skills/_shared/messages/plugin/` and findings, failures and commands of the verification and marketplace
  tools in `skills/_shared/messages/verify/`. Keep each code in one catalog. Portable engine diagnostics belong in
  `skills/_plugins/plugin-manager/plugin_manager/texts/`. The layout of a
  message stands only in `skills/_plugins/plugin-manager/messages/texts/`, what `ensure` says only in
  `skills/_plugins/plugin-manager/ensure/texts/`.
- The modules `messages` and `ensure` in `skills/_plugins/plugin-manager/` are delivered to other plugins by `setup`
  only on explicit request (`ensure.py --module`) or kept where they are present; `make.mk` and its tools are rolled
  out by `setup` as before. `skills/_shared/references/style.md` is a further delivered copy: its source stands there,
  the derived copy in `skills/setup/templates/sync/skills/_shared/references/` is written by `make sync-templates` and
  never edited. After a change to any of these originals, `make.mk` or the texts the checks use, run
  `make sync-templates`. Never edit `.plugins/plugin-manager/make.mk` or `tools/`. `ensure` uses `messages`, never the other way round. Each module has a
  `README.md`.
- The rules `setup` delivers have their only source in `skills/setup/templates/sync/.plugins/plugin-manager/rules/`.
- Checks: `make test`, `make verify`, `make check`.

<!-- plugin:coding-agent -->
## Coding-Agent
- Project knowledge: `.plugins/coding-agent/index.json` (under `.plugins/coding-agent/`)
- Coding rules: `.plugins/coding-agent/rules/`
- Changes via `coding-agent:work`, reviews via `coding-agent:review`, optimization via `coding-agent:optimize`
<!-- /plugin:coding-agent -->

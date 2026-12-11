# Working rules

- Never infer requirements from existing code. When requirements are missing or contradict each other, ask.
- Tests, downloads, model access, commit, push and publishing need the person's approval.
- Preserve edits that are not part of your task.

## This repository

- Runtime code lives under `skills/<skill>/`, code shared by several skills under `skills/_shared/`. What a plugin gets
  from another plugin lies under `skills/_plugins/<delivering plugin>/<area>/`. `scripts/` holds development tooling only.
- Python 3.10+, standard library only.
- What a person reads stands in `skills/_shared/messages/plugin/`, in German and English, never in code. The layout of a
  message stands only in `skills/_plugins/plugin-manager/messages/texts/`, what `ensure` says only in
  `skills/_plugins/plugin-manager/ensure/texts/`.
- The modules `messages` and `ensure` in `skills/_plugins/plugin-manager/` are rolled out to other plugins by `setup`:
  after a change there run `make sync-templates`. `ensure` uses `messages`, never the other way round. Each module has a
  `README.md`.
- The rules `setup` delivers have their only source in `skills/setup/templates/sync/.plugins/plugin-manager/rules/`.
- Checks: `make test`, `make verify`, `make check`, `make quality`. `make test-behavior` starts a model and needs its
  own approval.

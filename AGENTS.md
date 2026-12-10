# Working rules

- Never infer requirements from existing code. When requirements are missing or contradict each other, ask.
- Tests, downloads, model access, commit, push and publishing need the person's approval.
- Preserve edits that are not part of your task.

## This repository

- Runtime code lives under `skills/<skill>/`, code shared by several skills under `skills/_shared/`. `scripts/` holds
  development tooling only.
- Python 3.10+, standard library only.
- What a person reads stands in `skills/_shared/messages/plugin/`, in German and English, never in code. What `ensure`
  says stands only in `skills/_shared/ensure/texts/`.
- `skills/_shared/ensure/` is rolled out to other plugins by `setup`: after a change there run `make sync-templates`.
- Checks: `make test`, `make verify`, `make check`, `make quality`. `make test-behavior` starts a model and needs its
  own approval.

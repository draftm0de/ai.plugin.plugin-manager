# Model evaluations of the Manager skills

The separate [`create --kind plugin` acceptance cases](plugin_create_acceptance.md) specify
manual checks for licensing questions and conversation language. They are not run by
the harness below and have not been executed merely by adding the specification.

Model calls may consume credits and run only on an explicit call.

## Skill behavior (setup, docs, modify)

`make test-behavior-skills CLI=claude` (or `codex`, optionally `CASE=<id>`, `python3 -B tests/behavior/run_skills.py --list`)
gives the model the real skill texts, the output of the helper commands the skill starts with (fictional, already run) and the
conversation so far. It has no tools and answers with the reply and the commands it would run. The grading is deterministic:
language of the stop message (English for a bare command, the person's language otherwise), the pointer to
`/plugin-manager:setup`, no questions where none belong, no forbidden command (for example `modify.py` without `--dry-run`
before a yes). The cases are in `tests/fixtures/skills/cases.json` and, those that expect `hands_over_to` (which the managed runner does not know), in `tests/fixtures/skills/handover_cases.json`; the deterministic unit tests of the cases and the grading
are `tests/unit/behavior/test_skill_cases.py`.

This evaluates the instruction texts with a model. It does not test host routing (`/plugin-manager:<skill>` reaching the
skill); that needs a host, see `make test-native` and `make install-local` in the marketplace. Model calls may consume credits and answers vary.

# Rules for all code

## Texts for people

- No fixed text for people in program code. What a person reads is kept in data files, apart from the logic that selects it.

## Failure and stop messages

- Failure and stop messages follow the communication standard of the plugin, `skills/_shared/references/style.md`.
- A call form is named for both hosts: `/<plugin>:<skill>` (Claude) and `$<plugin>:<skill>` (Codex).
- A finished message printed by a script is passed on unchanged: not translated, shortened or extended.

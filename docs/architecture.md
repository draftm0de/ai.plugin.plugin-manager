# Repository architecture / Repository-Struktur

- `AGENTS.md`: common agent rules, managed by the Manager in plugin repositories; `CUSTOM.AGENTS.md`: the plugin's own instructions.
- `SCOPE.md`: confirmed goals, non-goals and acceptance criteria; draft until agreed.
- `skills/<name>/SKILL.md`: public skill entry points for plugins.
- `skills/<name>/scripts/`: distributed runtime; no imports from a developer checkout.
- `skills/setup/scripts/`: the setup state helper, entry `setup_state.py` and package `state/` (public API in `state/__init__.py`); `prerequisites.py` is the write-free Git check at the start of setup, apart from the state helper, which runs no Git.
- `skills/_shared/`: optional shared runtime/rules, no extra SKILL.md.
- `scripts/`: development, validation and distribution helpers only.
- `tests/unit/`, `tests/integration/`, `tests/contracts/`: deterministic tests.
- `tests/behavior/`: explicit model tests, host runs included; `tests/native/`: explicit tests with real external tools, without a model.
- `tests/fixtures/`, `tests/support/`: fictional data and shared helpers.
- `docs/standards/`: coding, message, test and skill standards, managed by the Manager and identical in every plugin (plugin repositories only; edited only in `skills/_shared/templates/plugin/sync/docs/standards/`).
- `docs/`: maintained documentation. Do not duplicate authoritative product facts.
- `.local/marketplace.json`: ignored machine-local associations, never committed.

Plugin repositories have plugin.json and derived host manifests, never marketplace
catalogs. Marketplace repositories have marketplace.json and derived host catalogs,
never new embedded plugins. GitHub repository creation is outside these tools.

Runtime scripts take no location or state from module globals or `__file__`. What a script reads from
the parent (manifests, templates, message texts), the root of the running Manager and the name of the
running plugin come in as ONE explicit context (`runtime_context.py`) with no default value anywhere:
- The context and its single resolver live in `skills/_shared/scripts/` (the resolver is shared code and
  imports nothing from `setup`). It holds the data root, the scripts folder, the Manager root, the message texts and
  the plugin name; `Locations`, `MessageContext` and the setup `Context` are replaced by it.
- Only the entry files read `__file__`, once, and pass their location to the resolver: `setup_state.py`,
  `prerequisites.py`, `modify.py`, `workflows.py`, `documentation.py`, `plugin_audit.py`, `standards_check.py`,
  `operator_language.py`, `messages_base.py` and `verify/__init__.py`.
- What only `setup` needs (the kinds, template base and skeleton, `lock_path`) is a layer that `setup` builds
  on top of the shared context in `skills/setup/scripts/state/context.py`.
- `messages_base.py` takes the texts folder and plugin name as required parameters.
- Shared scripts are code, never part of the context, and the shipped command line has no option for it.
  Code callers, tests included, pass their own data. A contract test checks the `__file__` rule.

Root scripts are not shipped runtime. Keep runtime dependencies inside the plugin
payload. Do not store user state in the installed plugin. Use only needed directories.
Before claiming completion, compare implementation against each confirmed requirement
and distinguish missing evidence from verified contradictions. Files existing and
structural checks passing do not prove domain behavior or host acceptance.

Die Struktur ist eine Entwicklungsregel, keine Garantie für LLM-Verhalten. Das
bestätigte Zielbild bleibt maßgeblich. Fehlende Belege und tatsächliche Widersprüche
getrennt berichten; fachliche Erfüllung braucht Source-Review und passende Tests.

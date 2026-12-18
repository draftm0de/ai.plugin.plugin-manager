# T02 – Serve plugin questions, messages and failures through the embedded runtime

- status: open
- target: messages

## Acceptance

<a id="engine-consumer-catalogs"></a>
### Keep domain content with its provider

- anchor: Two isolated plugin catalogs with the same keys and different German and English texts.
- measure: Messages.text and the text CLI substitute named facts from the selected consumer and language. Neutral commands remain unchanged. The engine requires no provider-specific keys and imports no provisioning implementation.

<a id="engine-question-data"></a>
### Return fixed questions and choices

- anchor: Messages.question and messages.py question <id> --language <tag> --json.
- measure: Compare the license-holder question and a choice question in German and English with the selected catalog. Preserve wording, choice order and stable IDs. The engine does not ask the question, store the answer or choose the next step.

<a id="engine-failure-rendering"></a>
### Render a failure once

- anchor: Failure(code, **facts), Messages.failure, run and the failure CLI.
- measure: For a missing file and a deliberate stop, compare cause, affected path, change status and remedy against the expected localized layout. The command frame emits one finished message. Existing callers still render their known codes without raw tracebacks.

<a id="engine-catalog-validation"></a>
### Detect invalid catalogs

- anchor: Messages.validate and messages.py validate, with --json for machine consumers.
- measure: A matching language pair passes. Missing languages, unknown keys, differing placeholders and missing facts yield identifiable diagnostics without crashing. JSON output parses without prose on stdout. Failed validation exits 1 and an invalid call exits 2.

<a id="engine-style-source"></a>
### Keep one editorial source across the transition

- anchor: Bundle STYLE.md, messages/USAGE.md, messages/README.md and the current protected style distribution.
- measure: Compare the new standard with the existing language, address, question, approval and reporting rules. Existing skill references and the versioned-copy protection still work. A copied engine renders messages without a separate installed Plugin Manager.

## Do

Use T01's consumer context and expose Messages, Failure and the shared command handling through the public runtime. Provide text, question, failure and validate with --language, --json and named values where needed. Keep project preference, fallback and read-only behaviour. Separate the plugin and verification catalogs by responsibility. Keep layouts and engine diagnostics with the engine. Document Python and CLI examples. Coordinate any transition copies with the current generator and preserve a single editorial source.

## Do not

Do not change dialogue order, approval requirements or saved operator preferences. Do not remove legacy delivery paths or rules before their consumers migrate. Do not require Coding Agent at runtime or automatically rewrite fixed wording.

## Changes

Needs T01 local loading. Extend scopes/messages.md#texts-in-catalogues beyond the single plugin catalog and setup_state.py questions while preserving their consumers. Retain #operator-language and the conduct in #communication-standard. Move editorial ownership to the bundle with a compatible old path until T07–T10. Keep scopes/plugin.md#standard-delivery and scopes/provisioning.md#standard-protection during transition. Inspect messages/base.py, skills/setup/scripts/setup_state.py, scripts/sync_templates.py and tests/contracts/test_communication_standard.py. Open decision from scopes/messages.md#cli-help: does the catalog rule cover command-line option help? For changed agent instructions plan old/new comparisons for question routing, exact forwarding and approval wording, with counts and results before release. Concept chapters 9–10, 38, 40, 43.

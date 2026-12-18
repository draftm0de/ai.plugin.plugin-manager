# messages

Define communication, operator language, bilingual catalogs and the portable message engine with its standalone renderer.

- status: approved

<a id="communication-standard"></a>
## Communication across all five skills

- status: approved
- realised: yes
- evidence: skills/_shared/references/style.md; tests/contracts/test_communication_standard.py; tests/contracts/test_handover_communication_standard.py

The English, host-independent `skills/_shared/references/style.md` is the sole editorial source. It covers language, address, questions, approvals and reporting. All five skills refer to it under “Read first”. This reference leaves their fixed question and approval wording intact. The standard applies even when the optional Python module is absent. See [distribution](plugin.md#standard-delivery) and [version protection](provisioning.md#standard-protection).

<a id="operator-language"></a>
## Project language and fixed wording

- status: approved
- realised: yes
- evidence: skills/_shared/references/operator-language.md; skills/_shared/references/operator-language-helper.md; skills/_shared/references/message-standard.md; skills/_shared/scripts/operator_language.py

The helper reads and saves the preference for the selected project. A writing skill resolves it before domain questions. A read-only skill reuses it or falls back to the person's language, then English, without asking or saving. Documentation languages are separate. Fixed catalog texts retain the stored language and informal German address even if the person requests another form of address. This is an accepted deviation. Catalog redesign was outside that decision.

<a id="texts-in-catalogues"></a>
## Message ownership and rendering

- status: approved
- realised: yes
- evidence: AGENTS.md; skills/_plugins/plugin-manager/messages/README.md; skills/_plugins/plugin-manager/messages/base.py; skills/_shared/references/messages.md; skills/_shared/references/message-standard.md; skills/_shared/messages/plugin/de.json; skills/_shared/messages/plugin/en.json

Keep German and English plugin wording and fixed questions in `skills/_shared/messages/plugin/`. Verification and marketplace findings, failures and commands, including shared codes, live in `skills/_shared/messages/verify/`. Keep neutral commands in the owner's `neutral.json`. The two catalogs are read together by `Texts.of`. Each domain code has one source. The tool copies receive their own subset through [template synchronization](plugin.md#delivered-copies).

Within `skills/_plugins/plugin-manager/`, `messages/texts/` owns layout and command frame wording, `plugin_manager/texts/` owns engine diagnostics and `ensure/texts/` owns ensure wording. The existing `messages/base.py` renderer combines codes, facts and templates for causes, effects and remedies. Fixed setup questions still come from `setup_state.py questions`.

The [module-specific rule](plugin.md#module-rules) governs consumers of messages. Plugins without it retain the general communication rules. The renderer has no dependency on ensure.

## Portable message engine

The [embedded launcher](plugin.md#runtime-public-access) exposes `Messages(context)` and `Failure` through `plugin_manager`. Context supplies the owning plugin, paths and language. Domain logic chooses codes and facts. Skills control dialogue, approval and next steps and may combine fixed parts with their own explanations. The engine neither writes preferences nor installs modules. The existing standalone renderer and optional delivery remain supported.

<a id="engine-runtime-entry"></a>
### Extend the existing launcher and public package

- status: approved
- realised: yes
- interface: skills/_plugins/plugin-manager/run.py messages, run.py script and the public plugin_manager package.
- measure: In an isolated consumer, import Messages and Failure alongside Paths and Context. Use Messages(context) with the immutable T01 context. From an unrelated working directory, exercise text, question, failure and validate through the launcher with --language, --json and named values where needed. Existing script invocation still passes its arguments and context.

<a id="engine-consumer-catalogs"></a>
### Keep domain content with its provider

- status: approved
- realised: yes
- interface: Two plugin roots with the same keys, different German and English catalogs, neutral commands and named placeholders.
- measure: Messages.text and the text command return the selected consumer's wording and facts in the requested language. Switching consumer or language leaves earlier contexts unchanged. Neutral commands remain unchanged. The engine requires no Plugin Manager domain keys, hard-coded consumer path or project preference write.

<a id="engine-question-data"></a>
### Return fixed questions and choices

- status: approved
- realised: yes
- interface: Messages.question and run.py messages question <id> with JSON output.
- measure: Compare a rights-holder question and a choice question in German and English against the selected catalog. Preserve wording, choice order and stable IDs where supplied. The engine returns the data without prompting, storing answers, granting approval or choosing the next step.

<a id="engine-failure-rendering"></a>
### Keep structured failures usable before rendering

- status: approved
- realised: yes
- interface: Failure(code, **facts), Messages.failure, the shared command handler and the failure command.
- measure: For a missing file and a deliberate stop, the caller can read code and facts independently of the language. The human-facing path renders the localized cause, affected path, change status and remedy exactly once. Machine output is parseable JSON without extra prose. Existing consumers still render known failures without raw tracebacks.

<a id="engine-catalog-validation"></a>
### Detect invalid catalogs and incomplete requests

- status: approved
- realised: yes
- interface: Messages.validate, run.py messages validate --json and lookup diagnostics.
- measure: A matching language pair passes. Report missing languages and differing keys or placeholders during validation. An unknown lookup key or a missing required value produces an identifiable controlled diagnostic. Successful validation exits 0, failed validation exits 1 and invalid invocation exits 2.

<a id="engine-style-source"></a>
### Preserve the communication standard and current delivery

- status: approved
- realised: yes
- interface: Plugin Manager STYLE.md, the existing protected style copy, setup_state.py questions, messages/base.py and separately distributed verification tools.
- measure: Compare existing and updated consumers on identical fixtures. Language, address, fixed wording, approval and reporting behaviour remain intact. Existing references resolve, checks still obtain their texts, and the protected copy is not silently overwritten. Only one editorial source is maintained.

<a id="engine-portable-handoff"></a>
### Make T01 and T02 transferable together

- status: approved
- realised: yes
- interface: Isolated copy of T01 and T02 with engine texts, a foreign plugin manifest and catalogs, module README and USAGE, and reusable acceptance fixtures.
- measure: In a clean Python 3.10+ environment run the documented text, question, failure and validation examples on the copy. They work with the standard library, without the original checkout, host cache, installed Coding Agent, provisioning or versioning. The documented handoff inventory identifies code, resources, tests, entry points and documentation separately from consumer-owned catalogs and STYLE.md.

### Implementation and evidence

The [usage and handoff inventory](../../../skills/_plugins/plugin-manager/USAGE.md) separates the launcher, Python package, renderer, resources, documentation and tests from each consumer's manifest, catalogs and communication standard. The bundle stays in Plugin Manager. Transfer to Coding Agent after T09a and subsequent adoption of a returned copy require separate work and compatibility evidence.

- The [portable integration cases](../../../tests/integration/messages/test_engine.py) exercise the first five measures and the isolated handoff with two foreign plugins. The launcher dispatches through `plugin_manager/commands.py`, the API in `engine.py` uses `catalog.py` for file access and validation. [Script tests](../../../tests/integration/plugin/test_bundle.py) cover forwarding and compatibility.
- The [delivery cases](../../../tests/integration/messages/test_catalog_delivery.py) compare the single and split catalogs and exercise both standalone tool variants. The communication standard contracts and versioned ensure integration cases cover [source ownership](#communication-standard) and [copy protection](provisioning.md#standard-protection).
- Accepted on 2026-12-18. Full `make test` (test-c4a13ac972fe4621a3d09cf1fa02bc25) and pre-acceptance `make check` (test-21150cf32e7248df9525b1c82ac66e39) passed with 1,040 tests each and no skips on Python 3.15 in the app sandbox. `make verify` reported valid structure and documentation. Explicit Ruff checks of bundle files outside default discovery reproduced existing BLE001 in run.py and TRY004 in paths.py. Python 3.10 itself, a transfer of the test tree and installed host behavior were not exercised.

<a id="engine-instruction-effect"></a>
### Effect of the revised agent instructions

- status: waived
- realised: no
- evidence: NOT_RUN

The operator waived the effect comparison for T02 only. Zero model runs and no results for catalog placement, question routing, exact forwarding or approval wording. Functional evidence does not establish how agents follow those instructions.

<a id="cli-help"></a>
## Unresolved coverage of command-line help

- status: open
- realised: no
- evidence: skills/setup/scripts/create.py; skills/skill/scripts/skill.py; skills/setup/scripts/setup_state.py

The [initial analysis](../scope.md#initial-analysis) found option help in create.py, skill.py and setup_state.py. Whether the catalog rule covers it is undecided. The original catalog requirement was recorded as not fully realised. No full catalog audit or conformance claim follows from this migration.

<a id="optional-delivery-limits"></a>
## Evidence limits

- status: approved
- kind: boundary

Static and deterministic checks of the standard, references, flows and rules do not establish host dialogue or model behaviour. Such checks need separate approval. The AGENTS.md wording was reviewed by reading. The documentation under .plugins/plugin-manager/docs may lag the change.

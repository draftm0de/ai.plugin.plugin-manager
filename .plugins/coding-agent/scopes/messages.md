# messages

Define communication, operator language, bilingual catalogs and the optional message renderer.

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

In this repository store texts people read in the German and English plugin catalogs, never in code. The layout belongs only in the messages module's texts and the words of ensure only in its own texts. The renderer combines codes, facts and templates. The failure and stop message rules specify the cause, effect and remedy. Shared fixed questions are served by `setup_state.py questions`.

The [module-specific rule](plugin.md#module-rules) governs consumers of messages. Plugins without it retain the general communication rules. The renderer has no dependency on ensure.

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

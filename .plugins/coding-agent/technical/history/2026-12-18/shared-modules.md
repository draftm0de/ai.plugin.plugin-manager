# shared-modules

Describes the modules as the repository's AGENTS.md, their READMEs and their tests state them.

- status: approved

<a id="ensure-uses-messages"></a>
## ensure uses messages, never the other way round

- status: approved
- realised: yes
- evidence: skills/_plugins/plugin-manager/ensure/ensure.py; tests/integration/ensure/test_ensure_modules.py
- replaced: "the modules messages and ensure are rolled out to other plugins by setup"

The modules messages and ensure are no longer part of the default delivery. setup delivers them only on explicit request or keeps them where present: ensure.py --module messages brings the module messages and its rule file; --module ensure brings ensure and, because ensure uses messages and messages never uses ensure, messages in the same plan. Without the option a module that the target lacks is not created; a present module is listed as update when it differs; ensure present and messages missing is listed as create for messages; nothing is ever removed; plugin.json gets no new field. Only the ensure.py of the Plugin Manager installation holds the module templates: the copy in another plugin works as before for its own templates and refuses --module with its own message. The entry point for a plugin without a module is documented in the setup flow existing.md, the reference ensure.md, both READMEs and the AGENTS section delivered to plugins.

<a id="module-rules"></a>
## The rules that need a module stand in their own rule file

- status: approved
- realised: yes
- evidence: skills/setup/templates/sync/.plugins/plugin-manager/rules/messages.md; tests/contracts/test_delivered_rules.py; tests/integration/ensure/test_ensure_modules.py

The delivered rules general.md and python.md are module-neutral (no fixed texts for people in code; failure and stop messages follow the communication standard) and hold no duty to use a module and name no module path or module name in code quotes. The detailed rules that need the module stand in .plugins/plugin-manager/rules/messages.md. That file is created only when the folder skills/_plugins/plugin-manager/messages/ exists in the target or --module requested messages (also as the dependency of ensure, in the same plan); where it exists it is kept, updated like the other rules and never removed. Existing plugins keep their delivered rules until setup updates them.

<a id="texts-in-catalogues"></a>
## Texts a person reads stand in German and English catalogues

- status: approved
- realised: no

AGENTS.md states that what a person reads stands in skills/_shared/messages/plugin/ in German and English, never in code, and that the layout of a message and what ensure says have their own text folders. For plugins that use the module messages, the rule file messages.md carries the detailed rules; plugins without the module are no longer bound to them by the delivered rules. Command line option help found in code is an open question of the initial analysis. The fixed catalogue texts keep their stored operator language and informal German address and do not adapt to an explicit wish for another address: an accepted deviation from the communication standard, reworking the catalogue system is not part of this change (stated in message-standard.md and operator-language.md).

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Tests ran for the change of the communication standard (make test, 502 tests, 2026-12-17); the catalogues were compared with a snapshot of the earlier questions: only intro_files changed in both plugin catalogues, the ensure texts gained the failure ENSURE_MODULE_UNAVAILABLE. The behaviour of the module texts beyond that and the catalogue contents as a whole are not re-read.

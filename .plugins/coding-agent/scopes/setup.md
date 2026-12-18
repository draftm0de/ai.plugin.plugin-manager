# setup

Create or complete a plugin or marketplace, select the setup flow and obtain the required decisions.

- status: approved

<a id="setup-flows"></a>
## Choose the flow from the selected repository

- status: approved
- realised: yes
- evidence: skills/setup/SKILL.md; skills/setup/flows/existing.md; skills/setup/flows/marketplace.md; skills/setup/flows/new.md; skills/setup/flows/language.md; skills/setup/flows/change-language.md

Use the existing plugin flow if the root has `plugin.json`, even when both manifests exist. Use the existing marketplace flow for `marketplace.json` alone. Otherwise ask what to create. Never target the installation or an unrelated project. Resolve the [operator language](messages.md#operator-language) within the flow. Change a saved preference only on request.

Add what is missing and preserve the person's work. Follow the respective flow for licensing and the narrow exceptions allowing initial managed files to be created without a question. Explain replacements before approval. The [plugin](plugin.md#delivered-copies) and [marketplace](marketplace.md#marketplace-files) inventories differ.

<a id="setup-requests"></a>
## Optional modules and protected replacements

- status: approved
- realised: yes
- evidence: skills/setup/flows/existing.md; skills/_shared/references/ensure.md; tests/contracts/test_handover_communication_standard.py

Do not ask about absent modules during routine setup. On explicit request use the installed Manager's [module plan](provisioning.md#ensure-uses-messages) with `--module`, preview it and apply only after agreement. For a changed or outdated standard ask separately for that file alone, warn that local edits will be lost and offer to show differences first. Silence or refusal leaves it intact. Never offer to replace a newer copy. Follow the [exact path protection](provisioning.md#standard-protection).

<a id="module-path"></a>
## Open question about restricting module requests

- status: open
- realised: no
- evidence: skills/setup/flows/existing.md; skills/_shared/references/ensure.md

The approved setup description required an exact `--only` path for a module request. Both current instructions describe it as optional when restricting the module plan. Whether every module request must use it remains unresolved. The separate exact-path rule for replacing the communication standard is settled.

<a id="no-commit-no-publish"></a>
## Operator control

- status: approved
- kind: boundary

The [project boundary](../scope.md#core-sentence) applies. This skill never commits, pushes, installs or publishes. Follow the [communication standard](messages.md#communication-standard).

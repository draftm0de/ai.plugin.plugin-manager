# provisioning

Plan and apply repository file changes with the existing ensure tool, including optional modules and protected standards.

- status: approved

<a id="change-plan"></a>
## Inspect before applying

- status: observed
- realised: yes
- evidence: skills/_shared/references/ensure.md; skills/_plugins/plugin-manager/ensure/ensure.py; skills/setup/flows/marketplace.md

Use `ensure.py` with the calling skill and target. For a [marketplace](marketplace.md#marketplace-files) pass `--variant marketplace` on every call. An empty plan needs no work. Distinguish creation, replacement and section edits. Explain the loss of local edits on replacement. A conflicting Makefile stays unchanged even with `--apply`. Other entries can proceed under the [setup flow](setup.md#setup-flows).

<a id="ensure-uses-messages"></a>
## Resolve optional modules in one plan

- status: approved
- realised: yes
- evidence: skills/_plugins/plugin-manager/ensure/ensure.py; skills/_plugins/plugin-manager/ensure/README.md; skills/_plugins/plugin-manager/messages/README.md; skills/_shared/references/ensure.md; tests/integration/ensure/test_ensure_modules.py

Only the Plugin Manager installation has the module templates. Its `--module messages` plans the module and its [rule file](plugin.md#module-rules). Requesting `ensure` brings `messages` in the same plan. The dependency never runs in reverse. A copy in another plugin works with its own templates and refuses `--module` with a dedicated message.

Without a request do not create an absent module, except to supply missing messages for an existing ensure. Update differing modules already present. Remove nothing and add no field to `plugin.json`. See the [open setup question](setup.md#module-path) about restricting a request.

<a id="standard-protection"></a>
## Protect a versioned copy

- status: approved
- realised: yes
- evidence: skills/_plugins/plugin-manager/ensure/ensure.py; skills/_shared/references/ensure.md; tests/integration/ensure/test_ensure_versioned.py

List a missing [standard](messages.md#communication-standard) as `create`. For a differing copy compare the integer in the first five lines numerically. A lower number gives `standard-outdated`, an equal number with different content or an unreadable number gives `standard-changed`, and a higher number gives `standard-newer`.

Plain `--apply` writes none of these three. Only after [separate consent](setup.md#setup-requests) may the first two be replaced using `--apply --only skills/_shared/references/style.md`. A directory prefix is insufficient. Never overwrite a newer copy. This protection applies to versioned copies only, currently the standard. Other files and modules retain their normal update behaviour.

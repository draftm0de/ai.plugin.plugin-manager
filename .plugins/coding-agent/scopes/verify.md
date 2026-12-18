# verify

Check plugin and marketplace structure and documentation without modifying the repository.

- status: approved

<a id="verify-read-only"></a>
## Report structure and documentation independently of host acceptance

- status: approved
- realised: yes
- evidence: skills/verify/SKILL.md; skills/_shared/scripts/verify/structure.py; skills/_shared/scripts/verify/docs.py

Detect the repository kind and run the structure and documentation checks. Report findings and documentation warnings separately from unverified host acceptance and remote content. Missing local checkout mappings can limit local checks without invalidating the published structure. Do not repair files, execute target code, install or run tests.

<a id="check-entry"></a>
## Shared check commands

- status: observed
- realised: yes
- evidence: skills/setup/templates/sync/.plugins/plugin-manager/make.mk; skills/setup/templates/marketplace/sync/.plugins/plugin-manager/make.mk; skills/_shared/scripts/verify/common.py

Both [plugin](plugin.md#delivered-copies) and [marketplace](marketplace.md#marketplace-files) Make integrations call these checks through `make verify`. The two scripts share repository readers in `common.py`. The separate `make check` operation checks [metadata](plugin.md#plugin-sync) or [catalogs](marketplace.md#catalog-sync).

<a id="no-commit-no-publish"></a>
## Operator control

- status: approved
- kind: boundary

The [project boundary](../scope.md#core-sentence) applies. This skill never commits, pushes, installs or publishes. Follow the [communication standard](messages.md#communication-standard).

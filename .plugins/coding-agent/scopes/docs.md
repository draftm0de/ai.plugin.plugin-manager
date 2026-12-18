# docs

Create documentation in selected languages, refresh generated pages and report missing content.

- status: approved

<a id="docs-generates"></a>
## Generate pages from available evidence

- status: approved
- realised: yes
- evidence: skills/docs/SKILL.md; skills/docs/references/workflow.md

Create the documentation structure and regenerate the generated pages. Report gaps as warnings. Do not invent editorial text. Keep documentation languages independent of the [operator language](messages.md#operator-language). The workflow describes how to obtain a missing marketplace reference for a plugin.

<a id="documentation-helper"></a>
## Generation and validation

- status: observed
- realised: yes
- evidence: skills/_shared/scripts/documentation.py; skills/setup/scripts/create.py; skills/modify/scripts/modify.py; skills/_shared/scripts/verify/docs.py

The workflow calls `documentation.py scaffold` from the shared scripts directory. Setup and modify also import marketplace helpers from this file. Generation belongs here and [documentation checks](verify.md#verify-read-only) are also used independently.

<a id="no-commit-no-publish"></a>
## Operator control

- status: approved
- kind: boundary

The [project boundary](../scope.md#core-sentence) applies. This skill never commits, pushes, installs or publishes. Follow the [communication standard](messages.md#communication-standard).

# modify

Preview and apply supported changes to plugin or marketplace properties after explicit approval.

- status: approved

<a id="modify-confirms"></a>
## Approve the exact values before writing

- status: approved
- realised: yes
- evidence: skills/modify/SKILL.md

For a plugin offer name, display name and description. For a marketplace offer name and display name only. Show the consequences of the dry run and write only after an explicit yes to those values. Leave documentation, tests and the repository URL unchanged.

<a id="no-commit-no-publish"></a>
## Operator control

- status: approved
- kind: boundary

The [project boundary](../scope.md#core-sentence) applies. This skill never commits, pushes, installs or publishes. Follow the [communication standard](messages.md#communication-standard).

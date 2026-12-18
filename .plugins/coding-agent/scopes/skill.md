# skill

List and create skills, change descriptions and bring existing skills into line with the communication standard.

- status: approved

<a id="skill-adds-or-describes"></a>
## Manage skills in a plugin repository

- status: approved
- realised: yes
- evidence: skills/skill/SKILL.md; skills/skill/scripts/skill.py; tests/integration/skill/test_skill_standard.py

Work only in a plugin repository and write through the skill helper. Add a skill or change its description without authoring the skill's behaviour. List whether each skill refers to the [standard](messages.md#communication-standard). New skills refer to it under “Read first”. Add the standard file if missing and never overwrite it.

<a id="skill-standard"></a>
## Update an existing skill on request

- status: approved
- realised: yes
- evidence: skills/skill/SKILL.md; skills/skill/scripts/skill.py; tests/contracts/test_skill_standard_command.py

Preview `standard` for one skill and require explicit consent before writing. Restore a missing standard file even if the reference exists. Insert or append the reference when absent. Plan no change if both exist. The short description and the `skill_task` menu omit this command. Whether a model routes a request to it was not measured.

<a id="no-commit-no-publish"></a>
## Operator control

- status: approved
- kind: boundary

The [project boundary](../scope.md#core-sentence) applies. This skill never commits, pushes, installs or publishes. Follow the [communication standard](messages.md#communication-standard).

# 🛠 :skill

[Deutsch](../../de/skills/skill.md) | **English**

[Home](../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md) · [Development](../development.md) · [Shared files](../files.md)

## Description

With `skill` you add a new skill to your plugin or change the description of an existing one. A new skill gets its files with the fixed layout; what it should do you write afterwards yourself, or describe it to the assistant.

## Workflow

1. Checks that the folder is a plugin repository.
2. Without a request it asks what to work on and shows the existing skills. With a request it starts right away and asks only for what is missing.
3. New skill: creates `skills/<name>/SKILL.md`, `skills/<name>/requires.json` and `commands/<name>.md` and names the files. A file under `commands/` that an existing skill lacks is added.
4. Change a description: shows the current one, proposes the new one and writes only after your yes.

### Questions from the workflow

| Question | What is it? | Mind |
| --- | --- | --- |
| What should I work on? | Add a new skill or change a description | Asked only when you give no request. |
| What should the skill be called? | The name in the call `/<plugin>:<name>` | Lowercase letters, digits and single hyphens. |
| What does the skill do, in one sentence? | The description of the new skill | The assistant uses it to tell what the skill is for. |
| Which skill should I change? | The skill whose description changes | The existing skills are the choices. |
| May I write? | Above it stand the new description and the files that change | On "No" everything stays as it is. |

## Example

"Add a skill `count-words` that counts the words of a text."

## Reads and writes

Reads `plugin.json` and the name and description of your skills. Writes only the files named, in your plugin, never in the installed Plugin Manager. Nothing is committed or published.

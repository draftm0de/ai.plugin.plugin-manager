# Plugin Manager

[Deutsch](README.md) | **English**

<img src="assets/icon.png" alt="draftmode.io" width="48">

[Home](README.en.md) · [Installation](.plugins/plugin-manager/docs/en/installation.md) · [Skills](.plugins/plugin-manager/docs/en/skills.md) · [Concepts](.plugins/plugin-manager/docs/en/concepts.md)

Plugin Manager is a plugin that lets you create, develop and maintain, in one standard way,

- **plugins** and
- **marketplaces**.

Its own skills (`:setup`, `:docs`, `:modify`, `:skill`, `:verify`) guide you through each step.

## ⚡ Quick start

### Installation

You add the marketplace once and install Plugin Manager from it.

#### Claude

- [Claude CLI](.plugins/plugin-manager/docs/en/installation.md#claude-cli)
- [Claude Desktop App](.plugins/plugin-manager/docs/en/installation.md#claude-desktop-app)

#### ChatGPT

- [Codex CLI](.plugins/plugin-manager/docs/en/installation.md#codex-cli)
- [ChatGPT Desktop App](.plugins/plugin-manager/docs/en/installation.md#chatgpt-desktop-app)

### Setup

`/plugin-manager:setup`

In an empty, cloned repository with a GitHub address (`origin`), `setup` creates a new plugin or marketplace. In an existing plugin or marketplace it only adds what is missing.

In Claude Code you call the skills as above. In Codex write `$` instead of `/`, for example `$plugin-manager:setup`. In ChatGPT you describe the task or pick the skill.

### Building a plugin

You do not need a skill call to develop. After the setup you open the folder of your plugin and simply describe what you want, for example:

```text
I want a plugin that turns my meeting notes into a task list.
Every task should have a responsible person and, if one is mentioned, a date.
First ask me what is unclear.
```

## 🛠 Features

### :setup

Creates a new plugin or marketplace in an empty repository. An existing plugin only gets AGENTS.md, CLAUDE.md, an icon and, if you want, a license.

📖 [/plugin-manager:setup – More](.plugins/plugin-manager/docs/en/skills/setup.md)

### :docs

Checks the structure of the documentation, writes the generated pages anew and creates missing `skills/<skill>.md` pages. You get a report of what is missing where and what each area should contain.

📖 [/plugin-manager:docs – More](.plugins/plugin-manager/docs/en/skills/docs.md)

### :modify

Changes the name, display name and description. Shows the changes first and writes only after your yes.

📖 [/plugin-manager:modify – More](.plugins/plugin-manager/docs/en/skills/modify.md)

### :skill

Adds a new skill to your plugin or changes the description of an existing one. It does not write what the skill does.

📖 [/plugin-manager:skill – More](.plugins/plugin-manager/docs/en/skills/skill.md)

### :verify

Checks, read-only, that structure and documentation follow the rules.

📖 [/plugin-manager:verify – More](.plugins/plugin-manager/docs/en/skills/verify.md)

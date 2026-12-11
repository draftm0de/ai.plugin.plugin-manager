# 🛠 :setup

[Deutsch](../../de/skills/setup.md) | **English**

[Home](../../../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md)

## Description

You start here. In an empty, cloned repository `setup` creates a new plugin or marketplace with few files. In an existing plugin or marketplace it only adds what is missing. It does not replace your files; only the folders `skills/_plugins/plugin-manager/`, `.plugins/plugin-manager/rules/` and `.plugins/plugin-manager/tools/` and the file `.plugins/plugin-manager/make.mk`, which the Plugin Manager maintains, are brought to its version. You can call it again at any time.

## Workflow

The folder decides which way `setup` takes.

### New repository

The folder has no `plugin.json` and no `marketplace.json` yet.

1. Resolve the language.
2. Check the Git repository and the GitHub address (`origin`); if something is missing, `setup` names the commands and stops.
3. Ask whether it becomes a plugin or a marketplace.

For a **plugin** four blocks follow, each with a short introduction:

1. **Your plugin:** name, display name, publisher, description and, if you have one, the marketplace.
2. **License:** what others may do with your plugin.
3. **First skill:** if you want one now, its name and one sentence on what it does. Otherwise add it later with `skill`. Then `plugin.json`, `.claude-plugin/plugin.json`, the skill, `.gitignore`, the license and the marketplace entry are written.
4. **Companion files:** `AGENTS.md`, `CLAUDE.md`, an icon, the modules in `skills/_plugins/plugin-manager/`, the rules in `.plugins/plugin-manager/rules/` and the make targets with the `Makefile`, after your yes.

For a **marketplace** it asks for name, display name and publisher and writes `marketplace.json`, the catalogs for Claude and Codex and `.gitignore`. Then the make targets follow as for an existing marketplace.

Nothing is committed.

### Existing plugin

The folder has a `plugin.json`.

1. Resolve the language, if none is saved yet.
2. Name what is missing and write it after your yes:
   - `AGENTS.md`: if there is none, it is created with a few working rules.
   - `CLAUDE.md`: if there is none, it is created; it only points to `AGENTS.md`.
   - `assets/icon.png`: if there is no icon, a placeholder is created for you to replace with your own.
   - A section of the Plugin Manager in `AGENTS.md`, between `<!-- plugin:plugin-manager -->` and `<!-- /plugin:plugin-manager -->`. Among other things it points to the rules. Of `AGENTS.md`, `setup` keeps only this section current.
   - `skills/_plugins/plugin-manager/`: two modules that work even without the Plugin Manager installed. `ensure/` creates what the skills of your plugin need. `messages/` prints your messages in one layout; `ensure` uses it itself. The `README.md` of each module says how to use it. The modules are maintained in the Plugin Manager: if a file differs, `setup` replaces it after your yes, and your own changes in it are lost. Put your own texts into `skills/_shared/messages/plugin/` (`de.json`, `en.json`, `neutral.json` if needed); `skills/_shared/` is yours, the Plugin Manager writes nothing there. Your own templates lie in `skills/_shared/templates/`.
   - `.plugins/plugin-manager/rules/`: rules for the code of your plugin, `general.md` applies always, `python.md` to Python. If the folder is missing and the modules are already current, `setup` creates it without asking; if something of the modules is missing or differs too, it asks once for both. If existing rules differ, it asks before replacing them. With no, everything stays as it is and the next call asks again.
   - `.plugins/plugin-manager/make.mk` and `.plugins/plugin-manager/tools/`: make targets that also run without the Plugin Manager installed, for example in CI (Python 3.10 or newer). `make sync` generates the metadata from `plugin.json`, `make check` checks it, `make verify` checks structure and documentation. Asking about them works as for the rules.
   - In the `Makefile` a section between `# plugin:plugin-manager` and `# /plugin:plugin-manager` with the line `-include .plugins/*/make.mk`. If there is no `Makefile`, it is created; there `make` without a target only names the targets and writes nothing. In an existing `Makefile` everything outside the section stays unchanged, including what `make` without a target runs. Your own recipe for `sync`, `check` or `verify` may stay: `make` runs yours and that of the Plugin Manager. Only if your `Makefile` has a recipe for a target ending in `-plugin-manager`, such as `check-plugin-manager`, or a double-colon rule such as `check::`, `setup` does not change it and names the conflict, because `make` would otherwise drop a recipe or stop. Then give the target another name, or write the rule with a single colon, and call `setup` again.
3. If your plugin has no license yet, ask for it, for MIT also for year and rights holder. It writes `LICENSE`, the entry in `plugin.json` and `.plugins/plugin-manager/docs/license.md`. With "Decide later" nothing is written.
4. Say briefly what was written, or that nothing was missing.

### Existing marketplace

The folder has a `marketplace.json` and no `plugin.json`.

1. Resolve the language, if none is saved yet.
2. Add the make targets. They also run without the Plugin Manager installed (Python 3.10 or newer):
   - `.plugins/plugin-manager/make.mk` and `.plugins/plugin-manager/tools/`. If they are missing, `setup` creates them without asking. If they differ, it replaces them only after your yes; your own changes in them are lost.
   - In the `Makefile` the section with the line `-include .plugins/*/make.mk`, as for a plugin. Your own recipes for `sync`, `check`, `verify` and `install-local` may stay; there is a conflict only in the same cases as for a plugin.
3. Say briefly what was written, or that nothing was missing.

A marketplace gets nothing of what a plugin needs for its skills.

| Command | What it does |
| --- | --- |
| `make sync` | generates the catalogs for Claude and Codex from `marketplace.json` |
| `make check` | checks that the catalogs are current |
| `make verify` | checks structure and documentation |
| `make install-local` | builds packages from your local plugin folders and installs them as a separate development marketplace. `TARGET=codex` selects Codex, `DRY_RUN=1` only builds the packages. `.local/marketplace.json` says where the folders are, for example `{"sources": {"my-plugin": "../my-plugin"}}`. |

### Questions from the workflow

`setup` asks only what it cannot know itself, always in the same words.

| Question | What is it? | Mind |
| --- | --- | --- |
| Which operator language should I use? I will save it in .plugins/operator.json and add rules for it to .gitignore. | The language the Plugin Manager talks to you in | Only for you, never committed. |
| Plugin or marketplace? | A plugin is the package of skills, a marketplace the directory people install from | Create the marketplace first, then the plugins. |
| What is the technical name? | The identifier, for example in `/name:skill` | Lowercase letters, digits and hyphens. Changeable with `modify`. |
| What is the display name? | The readable name | Changeable with `modify`. |
| Who is the publisher? | Who publishes the plugin or marketplace | Visible. |
| What does the plugin do, in one or two sentences? | The description, also shown in the marketplace | "Still open" is allowed. |
| Which marketplace does the plugin belong to? | The marketplace folder the plugin is listed in | It is cloned on your machine. You can also go on without one. |
| Which licence? | What others may do with your code | MIT allows almost everything. Another licence needs its complete text. "Decide later" means that no rights are granted yet. |
| Which year goes into the copyright notice? (MIT only) | The year of the notice | |
| Who holds the rights? (MIT only) | Whom the rights belong to | This may differ from the publisher. |
| Next step: create the first skill? | Whether a skill is added right away | With "No, later" you add it with `skill`. |
| What should the skill be called? | The name of the first skill | Lowercase letters, digits and hyphens. |
| What does the skill do, in one sentence? | Its description | What it really does you write into its `SKILL.md`. |

## Example

`/plugin-manager:setup` (Codex: `$plugin-manager:setup`) in an empty, cloned repository, in your existing plugin or in your marketplace.

## Reads and writes

Reads the folder and its Git address. Writes only the files named above and the saved language; in the selected marketplace its entry, its catalogs and the note where the plugin lies on your machine.

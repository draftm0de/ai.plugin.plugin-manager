# ensure

## Purpose

Brings into a repository the files a skill needs, from the template folders of its plugin.

## Usage

Templates lie in `skills/<skill>/templates/` and `skills/_shared/templates/` (every skill). Below them `seed/` is created when missing, `sync/` is also overwritten when it differs, and `section/` updates only the section of this plugin in a file, between `<!-- plugin:<name> -->` markers, in a `Makefile` or `*.mk` file between `# plugin:<name>` markers. The path below these folders is the path in the repository.

Preview, which writes nothing and lists `create`, `update`, `section` or `conflict` per file:

`python3 -B skills/_plugins/plugin-manager/ensure/ensure.py --skill <skill> --target "<repository>" --message-language <tag>`

After the person agreed, the same call with `--apply`. `--only <path prefix>` restricts the call to files below that path.

`--module messages|ensure` also brings a runtime module of the Plugin Manager: `--module messages` the module `messages` with its rule file `.plugins/plugin-manager/rules/messages.md`, `--module ensure` the module `ensure` and, because it uses `messages`, `messages` too. Without the option a module the repository does not hold is not created; one it holds is listed as `update` when it differs, and a missing `messages` next to a present `ensure` is listed as `create`. Nothing is ever removed. Only the `ensure.py` of the Plugin Manager installation holds the module templates: the copy of another plugin refuses `--module` with its own message. To add a module to a plugin that has none, run that `ensure.py` with `--skill setup --target "<plugin repository>" --module messages` (or `--module ensure`), first without and then with `--apply`; `--only <exact path>` restricts the call to that path.

A delivered text that holds the line `standard-version: <number>` within its first five lines (`skills/_shared/references/style.md`) is a versioned copy. A differing copy is listed as `standard-outdated <path>` (lower number), `standard-changed <path>` (the same number, another text or an unreadable number) or `standard-newer <path>` (higher number). `--apply` alone writes none of them; an outdated or changed copy is replaced only with `--apply` and its exact path in `--only`, for example `--only skills/_shared/references/style.md` (a prefix such as `skills/_shared` never writes it), and a newer copy is never replaced, not even with `--only`.

`--variant <name>` reads only `skills/<skill>/templates/<name>/`, with the same three folders below it, and nothing from `skills/_shared/templates/`. Use it when a skill sets up another kind of repository.

### Make targets

A plugin can deliver targets for its repositories as `sync/.plugins/<plugin>/make.mk`. Name them `<method>-<plugin>` and attach each to the shared target without a recipe, such as `check: check-<plugin>`. The Plugin Manager's `setup` adds `-include .plugins/*/make.mk` to the Makefile, so a plugin ships no Makefile section of its own.

The repository may have a recipe of its own for a shared target such as `check`; make runs it and yours. `setup` reports a `conflict` and leaves the Makefile as it is only when the repository has a recipe for `<method>-<plugin>`, which make would drop, or a `::` rule such as `check::`, which stops make.

An included file must never decide what `make` without a target does, so wrap the rules of your `make.mk` like this, with the name of your plugin in the variable:

```make
MY_PLUGIN_DEFAULT_GOAL := $(.DEFAULT_GOAL)

check: check-my-plugin
check-my-plugin:
	@echo "what your plugin checks"

.DEFAULT_GOAL := $(MY_PLUGIN_DEFAULT_GOAL)
```

## Limits

- Change nothing in this folder; `setup` overwrites it.
- A foreign plugin's own copy of this module refuses `--module`: the module templates lie only with the Plugin Manager.
- Needs Python 3.10 or newer, the standard library only, the module `messages` in `skills/_plugins/plugin-manager/messages/`, a `plugin.json` with the plugin's name and a skill with a `SKILL.md`. Never writes into the installation of the running plugin.

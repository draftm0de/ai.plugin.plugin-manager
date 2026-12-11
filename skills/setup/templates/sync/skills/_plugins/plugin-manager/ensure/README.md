# ensure

## Purpose

Brings into a repository the files a skill needs, from the template folders of its plugin.

## Usage

Templates lie in `skills/<skill>/templates/` and `skills/_shared/templates/` (every skill). Below them `seed/` is created when missing, `sync/` is also overwritten when it differs, and `section/` updates only the section of this plugin in a file. The path below these folders is the path in the repository.

Preview, which writes nothing and lists `create`, `update` or `section` per file:

`python3 -B skills/_plugins/plugin-manager/ensure/ensure.py --skill <skill> --target "<repository>" --message-language <tag>`

After the person agreed, the same call with `--apply`. `--only <path prefix>` restricts the call to files below that path.

## Limits

- Change nothing in this folder; `setup` overwrites it.
- Needs Python 3.10 or newer, the standard library only, the module `messages` in `skills/_plugins/plugin-manager/messages/`, a `plugin.json` with the plugin's name and a skill with a `SKILL.md`. Never writes into the installation of the running plugin.

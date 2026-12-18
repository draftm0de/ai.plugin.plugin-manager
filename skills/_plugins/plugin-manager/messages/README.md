# messages

## Purpose

Prints every failure message of a plugin in one layout, in German and English, from text files. Use it for the plugin's own messages, so that no text for people stands in code.

## Usage

When the full embedded bundle is present, its `run.py messages` command and
`from plugin_manager import Messages, Failure` use this renderer. See `USAGE.md` beside
`run.py` for the portable examples. The optional module delivered alone keeps the following
standalone interface.

Put the texts into `skills/_shared/messages/plugin/en.json` and `de.json`, one entry per code with the same placeholders in both:

```json
{"failures": {"FILE_MISSING": {"cause": "there is no file at {path}", "fix": "Please choose an existing file"}}}
```

Raise the code with its facts and let the command frame print the message. In `skills/<skill>/scripts/<script>.py`:

```python
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS / "_plugins/plugin-manager"))
from messages import base as messages


def add_arguments(parser):
    parser.add_argument("--file", type=Path, required=True)


def operate(args, language, out):
    if not args.file.is_file():
        raise messages.Failure("FILE_MISSING", path=args.file, changed="none")
    out.write("%d\n" % args.file.stat().st_size)


sys.exit(
    messages.run(
        "<skill>",
        sys.argv[1:],
        messages.plugin_name_from(__file__),
        sys.stdout,
        sys.stderr,
        add_arguments,
        operate,
        messages.Texts.of(SKILLS),
    )
)
```

The script accepts `--message-language <tag>`. For a failure no script reported:

`python3 -B skills/_plugins/plugin-manager/messages/base.py --skill <skill> --message-language <tag>`

The module is optional. A plugin that has none gets it only on request: run the `ensure.py` of the Plugin Manager installation with `--skill setup --target "<plugin repository>" --module messages`, first without and then with `--apply`; `--only <exact path>` restricts the call to that path (the module `ensure` brings `messages` with `--module ensure`). Together with the module the rule file `.plugins/plugin-manager/rules/messages.md` is delivered.

## Limits

- Change nothing in this folder; `setup` overwrites it. Own texts go into `skills/_shared/messages/plugin/`; they cannot replace the layout.
- Needs Python 3.10 or newer, the standard library only, and this folder at `skills/_plugins/plugin-manager/messages/`. A `plugin.json` gives the name in the call to repeat. Needs no other module.

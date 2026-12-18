# Using the embedded message engine

The examples use a plugin named `ink` with `{"name":"ink"}` in its root `plugin.json`.
Place the bundle at `skills/_plugins/plugin-manager/` and the three JSON files from
`tests/fixtures/message_engine/` at `skills/_shared/messages/plugin/` in that plugin.
Python 3.10 or later and its standard library suffice. Neither setup nor installation is needed.

## Commands

Set `run` to the launcher's absolute path. These commands work from any folder.

```sh
run=/path/to/ink/skills/_plugins/plugin-manager/run.py
python3 -I -B "$run" --language de --json messages text labels.file path=map.svg
python3 -I -B "$run" --language en --json messages question owner
python3 -I -B "$run" --language de --json messages question color
python3 -I -B "$run" --language en --json messages failure MISSING skill=draw path=map.svg
python3 -I -B "$run" --language de messages failure STOP skill=draw path=map.svg stopped=true
python3 -I -B "$run" --language en --json messages validate
```

The first command returns `{"text":"Zeichnung map.svg"}`. Questions retain their ordered
choices and IDs. The skill asks the question and decides what to do with the answer.
Rendering a failure succeeds with exit 0 and prints the message once. With `--json` the
result includes `code`, `facts` and `message`. A failure raised by a running script instead
goes to stderr and exits 1.

Validation writes `{"valid":true,"errors":[]}` on success (0). A failed check (1) lists
errors such as `missing_language`, `key_mismatch` and `placeholder_mismatch` on stdout.
Unknown keys and missing values produce diagnostics on stderr (1). Invalid syntax exits 2.

## Python

Save this snippet in the plugin root as `<name>.py`. Replace `<name>` with your chosen
script name in `python3 -I -B "$run" --language de script "<name>.py"`.
For a caller with the bundle on its import path, pass `Context.from_root(root, language="de")`
instead. A new context selects a new language or plugin without changing an earlier one.

```python
from plugin_manager import Context, Failure, Messages, Paths

def show(context: Context):
    paths: Paths = context.paths
    messages = Messages(context)
    print(paths.messages)
    print(messages.text("labels.file", path="map.svg"))
    print(messages.question("color"))
    failure = Failure("MISSING", path="map.svg")
    print(failure.code, failure.facts)
    print(messages.failure(failure, skill="draw"))
    print(messages.validate())

show(context)
```

Keep matching keys and named placeholders in `de.json` and `en.json`. The plugin name
fills `{plugin}`. Supply other values by name. Keep commands in `neutral.json`.
`messages.text("commands.LIST")` returns the lines joined by newlines without executing them.
The renderer selects German for German tags and otherwise defaults to English.
It saves no preferences or answers.

## Portable inventory

Keep relative paths intact when copying the following files.

| Part | Files |
| --- | --- |
| Entry points | Bundle `run.py script`, `run.py messages` and `plugin_manager/__init__.py` |
| Code inside the bundle | `plugin_manager/{context,paths,catalog,engine,commands}.py` and `messages/base.py` |
| Bundle resources | `bundle.json`, `plugin_manager/texts/{de,en}.json` and `messages/texts/{de,en,neutral}.json` |
| Documentation | Root `BUNDLE.md`, bundle `USAGE.md` and `messages/README.md` |
| Portable checks | `tests/integration/messages/test_engine.py`, `tests/fixtures/message_engine/`, `tests/support/{message_engine,bundle,ensure_fixture}.py` and empty `__init__.py` files in `tests/`, `tests/support/`, `tests/integration/` and `tests/integration/messages/` |
| Additional repository checks | `tests/integration/plugin/test_bundle.py` and `tests/fixtures/bundle/consumer.py` cover T01 including the legacy preview and tool copies, which require the repository's extra files |

Create those empty initializers only in the portable copy. The repository’s own
`tests/__init__.py` locates its Makefile and loads additional script paths.
The portable checks build separate plugins and use isolated Python processes. From the
copied root, run `python3 -B -m unittest tests.integration.messages.test_engine` with test approval.
The consumer supplies its manifest, domain catalogs, skill flow and communication standard.
Plugin Manager keeps its own verification catalog under `skills/_shared/messages/verify/`.
Its sole editorial style source remains `skills/_shared/references/style.md` with its existing
protected delivery. Neither style nor provisioning, versioning or host caches are engine inputs.

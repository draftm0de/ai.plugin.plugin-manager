# Embedded Plugin Manager

The development checkout contains the launcher in `skills/_plugins/plugin-manager/`.
It needs Python 3.10 or later and the standard library. Setup still delivers only the existing
optional modules on their usual terms.

## Run a script

Save this example as `skills/demo/scripts/show.py` in the plugin.

```python
import sys
from plugin_manager import Context, Paths


def show(ctx: Context):
    print(ctx.plugin_name, ctx.language, ctx.paths.shared, sys.argv[1:])


if __name__ == "__main__":
    assert Paths.resolve(__file__) == context.paths
    show(context)
```

From any working directory, substitute the actual plugin location in this command.

```sh
python3 -B /path/to/plugin/skills/_plugins/plugin-manager/run.py --language de-AT script skills/demo/scripts/show.py "one argument"
```

The launcher resolves the script relative to the owning plugin. Absolute paths and links or
traversals leading outside it fail before execution. Run only trusted scripts. They run in the
same interpreter and retain the working directory. Arguments after the path belong to the script.
The script gets one frozen `context` global and can pass it to other functions.

Use `--help` for syntax. Before `script`, `--json` selects JSON for launcher help on stdout and
diagnostics on stderr. The script controls its own output. Exit codes are 0 for success, 1 for
failure and 2 for invalid invocation. A minimal copy without help texts still shows the syntax.

## Python callers

With the bundle on the Python import path, use `Context.resolve()` at a Python entry point.
For explicit injection, call `show(Context.from_root(plugin_root, language="en"))`.
Each call creates a separate value containing only `paths`, `plugin_name` and `language`.
The language stays as supplied or defaults to `None`. The renderer handles language fallback.

Discovery starts at the package or the supplied entry file. At the nearest manifest location
the order is `plugin.json`, `.claude-plugin/plugin.json`, then `.codex-plugin/plugin.json`.
An invalid first match or a bundle owned by another plugin stops discovery.
Explicit construction checks the given root directly. Neither form requires a target repository.

| Path | Location relative to the plugin |
| --- | --- |
| `plugin_root` | `.` |
| `manifest` | selected file above |
| `skills` | `skills/` |
| `bundle_root` | `skills/_plugins/plugin-manager/` |
| `shared` | `skills/_shared/` |
| `messages` | `skills/_shared/messages/` |
| `provisioning` | `skills/_provisioning/` |

The last three directories are optional. Consumers check them only when needed.

The bundle marker `bundle.json` requires only `{"schema": 1, "name": "plugin-manager"}`.
The schema must be an integer. The name identifies the bundle provider. The host plugin's
name comes from its own manifest. Loading leaves the marker unchanged and ignores all other
fields, including `version` and `checksum`. Payload hashing still uses the selected files.

Keep the reduced marker together with the updated runtime. The previous loader requires the
full marker with both a version and a checksum. The updated loader accepts either form.

## Messages

For fixed text, question data, failure rendering and bilingual catalog validation, see the
[message examples and handoff inventory](skills/_plugins/plugin-manager/USAGE.md).

# Read-only provisioning checksums

Use Python 3.10+ and the local bundle with its message engine and language files.
The caller resolves the selection, including any control files. Nothing scans for templates,
changes application files, modes or metadata, or stores results. Keep sources stable during a call.
Path checks cannot protect against concurrent replacements.

## Measure a selection

From a plugin root containing `plugin.json`, run

```sh
run=skills/_plugins/plugin-manager/run.py
printf '%s\n' '[{"type":"file","source":"plugin.json","target":"sample.json"}]' |
  python3 -I -B "$run" --json checksum
printf '%s\n' '{"before":[],"after":[{"type":"file","source":"plugin.json","target":"sample.json"}]}' |
  python3 -I -B "$run" --json compare
```

The same examples with the bundle on the Python import path are

```python
from plugin_manager import Context, checksum, compare

context = Context.from_root(".")
entries = [{"type": "file", "source": "plugin.json", "target": "sample.json"}]
print(checksum(context, entries))
print(compare(context, [], entries))
```

Supply one UTF-8 JSON array on stdin for `checksum`, or a Python list of dictionaries.
Choose one bundle, the total delivery or a variant such as default or marketplace.
Each entry requires a case-sensitive `target` relative to the delivery or enclosing bundle.
Targets must be unique within a list. Use slash-separated relative paths without empty,
`.` or `..` components, backslashes, NUL or drive prefixes.

| Required `type` | Other fields |
| --- | --- |
| `file` | `source` names a regular file relative to the plugin root, including inside nested bundles. No symlink in the path. |
| `section` | Same as file. Supply a file containing only the managed section, excluding all surrounding user text. |
| `bundle` | `entries` holds another resolved list. The bundle contributes its aggregate digest. |

Files and sections accept a boolean `executable` declaration, default false. An interpreter-launched
script needs no declaration. Retain each bundle's own declarations. Git, filesystem modes,
owners, timestamps and absolute locations play no part.

Mark the destination installation record (`installed.json`) with `installation_record: true`
and updater scratch entries with `temporary: true`. Both flags are optional booleans,
default false. An unrelated file called `installed.json` counts normally.
Exclude marked entries and the following items from delivery. Measurement ignores them on
source or target paths at any depth, in every selection, before reading their content.

- Directories named `.git` or `__pycache__` and their contents. Bundle targets count as directories.
- Files matching `*.pyc` or `*.pyo` or named `.DS_Store` or `Thumbs.db`.

## Interpret results

`checksum` returns `entries` and an aggregate `digest`. Each record contains exactly `target`,
`type`, `executable` (false for bundles) and `digest`. All digests are 64 lowercase SHA-256
hex digits. For a file or section, hash its bytes after converting CRLF to LF in memory only
if the entire input is valid UTF-8 without NUL. Keep lone CR, BOM, whitespace, comments and
final newline differences. Invalid UTF-8 or any NUL preserves every byte including CRLF.

Sort records by target in Unicode code point order. Hash the array encoded as UTF-8 without
a trailing newline using Python's `json.dumps(records, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`.
Sources identify what to read and do not enter this encoding.

For `compare`, send an object with `before` and `after`. Each side is a resolved input list
or an aggregate digest. Both lists are read at call time. Output records cannot replace source
lists. The example above reports

```json
{"available":true,"equal":false,"added":["sample.json"],"removed":[],"changed":[]}
```

Changes refer to sorted targets in the outer list. Compare child lists to locate changes
inside a bundle. With any digest, only `available` and `equal` are returned.
An omitted or null side (Python `None`) returns only `{"available":false}`. An empty list
is a known empty selection. Equality alone says nothing about age, compatibility,
ownership of local changes or a required migration.

Successful results go to stdout as JSON (exit 0). Invalid data including duplicate targets
raises `Failure` with code `checksum_input`. Missing, linked or unreadable sources raise
`checksum_source` with a `path` fact. Both exit 1 on the CLI. Extra arguments exit 2
(`invalid_invocation`). With `--json`, read the diagnostic object on stderr (`code`, `facts`).
Omit `--json` for one human message, using `--language de` before the command for German
or the English default. See [bundle usage](../../USAGE.md) for running scripts.

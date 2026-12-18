# provisioning

Plan and apply repository file changes with the existing ensure tool, including optional modules and protected standards. Measure and compare resolved delivery content without writing files.

- status: approved

<a id="change-plan"></a>
## Inspect before applying

- status: observed
- realised: yes
- evidence: skills/_shared/references/ensure.md; skills/_plugins/plugin-manager/ensure/ensure.py; skills/setup/flows/marketplace.md

Use `ensure.py` with the calling skill and target. For a [marketplace](marketplace.md#marketplace-files) pass `--variant marketplace` on every call. An empty plan needs no work. Distinguish creation, replacement and section edits. Explain the loss of local edits on replacement. A conflicting Makefile stays unchanged even with `--apply`. Other entries can proceed under the [setup flow](setup.md#setup-flows).

<a id="ensure-uses-messages"></a>
## Resolve optional modules in one plan

- status: approved
- realised: yes
- evidence: skills/_plugins/plugin-manager/ensure/ensure.py; skills/_plugins/plugin-manager/ensure/README.md; skills/_plugins/plugin-manager/messages/README.md; skills/_shared/references/ensure.md; tests/integration/ensure/test_ensure_modules.py

Only the Plugin Manager installation has the module templates. Its `--module messages` plans the module and its [rule file](plugin.md#module-rules). Requesting `ensure` brings `messages` in the same plan. The dependency never runs in reverse. A copy in another plugin works with its own templates and refuses `--module` with a dedicated message.

Without a request do not create an absent module, except to supply missing messages for an existing ensure. Update differing modules already present. Remove nothing and add no field to `plugin.json`. See the [open setup question](setup.md#module-path) about restricting a request.

<a id="standard-protection"></a>
## Protect a versioned copy

- status: approved
- realised: yes
- evidence: skills/_plugins/plugin-manager/ensure/ensure.py; skills/_shared/references/ensure.md; tests/integration/ensure/test_ensure_versioned.py

List a missing [standard](messages.md#communication-standard) as `create`. For a differing copy compare the integer in the first five lines numerically. A lower number gives `standard-outdated`, an equal number with different content or an unreadable number gives `standard-changed`, and a higher number gives `standard-newer`.

Plain `--apply` writes none of these three. Only after [separate consent](setup.md#setup-requests) may the first two be replaced using `--apply --only skills/_shared/references/style.md`. A directory prefix is insufficient. Never overwrite a newer copy. This protection applies to versioned copies only, currently the standard. Other files and modules retain their normal update behaviour.

## Read-only provisioning checksums

The caller selects sources and supplies resolved entries. The [module contract](../../../skills/_plugins/plugin-manager/plugin_manager/provisioning/README.md)
defines the wire format and the [usage guide](../../../skills/_plugins/plugin-manager/USAGE.md) gives examples.
The checksum capability performs no discovery, installation, declaration management, history lookup,
versioning, migration or conflict resolution. The [bundle format](plugin.md#runtime-metadata),
loader and existing delivery rules stay unchanged.

<a id="checksum-stability"></a>
### Compute reproducible entry and aggregate digests

- status: approved
- realised: yes

Use 64 lowercase SHA-256 hex digits. Hash the compact UTF-8 JSON array of records sorted by
case-sensitive slash-separated relative target, with sorted keys and unescaped Unicode.
Each record includes target, type, executable flag and content digest. Changing any of these
or membership changes the aggregate. Enumeration order, source location, timestamps and
ownership have no effect.

<a id="checksum-content"></a>
### Handle text and binary data consistently

- status: approved
- realised: yes

For hashing and comparison, normalize only CRLF to LF in memory for valid UTF-8 without NUL.
Preserve lone CR, BOM, whitespace, comments and final newline differences. Any NUL or invalid
UTF-8 preserves the entire byte sequence.

<a id="checksum-executable"></a>
### Use declared executability

- status: approved
- realised: yes

Only the caller's boolean executable declaration counts. Its default is false, including for
interpreter-launched scripts. Nested bundles retain their own declarations. Ignore Git state
and filesystem modes and change no permissions.

<a id="checksum-selection"></a>
### Measure only the selected delivery content

- status: approved
- realised: yes

For a bundle, complete delivery, default or marketplace selection, include actual file bytes,
control files, managed section sources alone and nested bundle digests. Marketplace-only edits
affect the total and marketplace selections alone. Reject symlinks in source paths.
At every depth exclude directories named `.git` or `__pycache__` and their contents, files
matching `*.pyc` or `*.pyo`, and files named `.DS_Store` or `Thumbs.db`. The caller marks updater
temporary items with `temporary: true` and the destination's installation record with
`installation_record: true`. Ignore both before reading. Other files named `installed.json` count.
These exclusions also govern future delivery. Connecting discovery, installation records and
exchange remains separate work.

<a id="checksum-comparison"></a>
### Distinguish available evidence

- status: approved
- realised: yes

Two resolved lists report equality and sorted added, removed and changed targets. Compare
child lists for detail within a changed bundle. A digest on either side permits equality only.
Missing data returns unavailable. Never infer age, compatibility, ownership of local changes
or migration requirements.

<a id="checksum-access"></a>
### Provide portable read-only access

- status: approved
- realised: yes

Use public `plugin_manager.checksum(context, entries)` and `compare(context, before, after)`
or the local `run.py checksum` and `run.py compare` with UTF-8 JSON on stdin. The optional
provisioning module injects its source reader into measurement and uses the existing context
and message engine. Return JSON on success (0), one localized diagnostic or machine-readable
error on stderr for failure (1) or invalid invocation (2). Write no application data or metadata.

[Isolated integration tests](../../../tests/integration/provisioning/test_checksum.py) check
the six measures through Python and CLI with fixed inputs, simulated ownership and a synthetic
Git index. The implementation gate passed 1,046 tests without skips on Python 3.15 in the app
sandbox (test-da2fc134ea85434297db27e74fecead8). Independent review confirmed both guides
are clear, complete and consistent after correcting the exclusion rules. Python 3.10 itself
and installed host behaviour were not exercised. Explicit Ruff outside default discovery
reproduced existing BLE001 in the launcher.

<a id="checksum-instruction-effect"></a>
### Effect of the checksum instructions

- status: waived
- realised: no
- evidence: NOT_RUN

The operator accepted F1 for T03 only. Zero model runs. Whether agents follow the instructions
and respect comparison limits remains unverified. Functional checks and documentation review
do not establish model behaviour.

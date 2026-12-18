# T03 – Compare runtime and provisioning content against confirmed versions

- status: open
- target: provisioning

## Acceptance

<a id="version-content-digest"></a>
### Compute repeatable SHA-256 digests

- anchor: checksum() and version.py checksum over equivalent trees and resolved delivery entries.
- measure: Different roots, enumeration order, timestamps and LF versus CRLF in defined text files yield equal digests. Changes in binary bytes, case, relative destination, delivery type, relevant executability, migration text and included bundle content or version change the digest. Own version and checksum fields do not.

<a id="version-source-scope"></a>
### Measure the delivered selection

- anchor: Separate fixtures for a bundle, complete provisioning, default and marketplace selections.
- measure: An edit confined to marketplace changes the total and marketplace digests and leaves default unchanged. Include entries use actual source contents. Excluded transient files never contribute. Reject symlink sources. No persistent manifest is created.

<a id="version-compatibility"></a>
### Separate content drift from compatibility

- anchor: compare() and Versioning.check for installed and offered versions.
- measure: Report unchanged, changed at equal version, compatible update, migration required, skip newer compatible installation and stop on newer installed major as distinct outcomes. Detect a stale recorded checksum independently. Invalid versions are rejected. No automatic bump or downgrade occurs.

<a id="version-baseline"></a>
### Compare against the confirmed content

- anchor: Versioning.diff and version.py diff with optional --reference.
- measure: On a local history with intermediate commits and uncommitted changes, compare against the matching confirmed digest. Report additions, removals and changed content. Accept a matching directory and reject a mismatched one. A bounded search without a match or Git reports an unavailable baseline while checksums and version comparisons still work.

<a id="version-write-boundary"></a>
### Update only the authorized original

- anchor: Versioning.set and version.py set --bundle or --provisioning --version <version>.
- measure: In isolated original and consumer fixtures, an explicitly selected original receives the confirmed version and matching digest together. Attempts against a received bundle fail without writes. A failed operation leaves the prior pair intact. check, checksum and diff write nothing.

<a id="version-public-output"></a>
### Support tools and agents

- anchor: Public plugin_manager access, version.py check, checksum, diff and set, module documentation.
- measure: Equivalent API and CLI comparisons report the same results. --json is parseable, diagnostics use the selected language and success, failure and invalid invocation use 0, 1 and 2. A missing baseline never produces a claimed full assessment.

## Do

Use T01 context and T02 diagnostics. Sort canonical relative paths and delivery attributes, serialize consistently in UTF-8, compute per-entry and aggregate sha256 digests. Document text and binary handling, portable executability, exclusions and baseline limits. Provide the public API, README.md, USAGE.md and guidance for PATCH, MINOR, MAJOR, compatibility and migration assessment. Start confirmed versioning at 1.0.0 only on an explicit decision. For T04 define the comparison input using representative resolved records, then integrate the actual resolver in T04.

## Do not

Do not implement template discovery a second time, install files, edit installed.json, fetch history, store snapshots, create commits or call a model. T04–T06 own application and migration. T11 owns the agent assessment and operator dialogue. Do not equate equal versions with equal contents.

## Changes

New capability under provisioning. Keep scopes/provisioning.md#change-plan, #ensure-uses-messages and #standard-protection and scopes/plugin.md#delivered-copies unchanged here. The integer standard-version comparison in skills/_plugins/plugin-manager/ensure/ensure.py remains separate until the migration. Needs T01 for loading and T02 for rendering. Before release settle how to identify a writable original reliably and document the text classification, executable-bit source and history bound. Plan old/new agent guidance comparisons for incompatible changes and unavailable baselines, with counts and results. Concept chapters 12, 21–27, 42–44.

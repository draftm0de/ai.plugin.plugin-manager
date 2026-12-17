# tests

Describes the test layout as tests/README.md states it; the tests themselves were not read.

- status: approved

<a id="test-layers"></a>
## Tests are grouped into unit, integration, contracts and external

- status: approved
- realised: yes
- evidence: tests/README.md

tests/README.md sorts tests into unit and integration per area, contracts for the shipped files, external for a real external tool; the repository holds no test layer with a real model; fixtures and support hold only data and helpers.

<a id="default-run"></a>
## make test runs unit, integration and contracts only

- status: approved
- realised: yes
- evidence: tests/README.md

make test never runs the external or model layers; make test case=<id> runs one case. The engine of Coding Agent provides make test.

<a id="sandbox-cause-fixed"></a>
## Tests run in the engine's sandbox without touching the plugin root

- status: approved
- realised: yes
- evidence: tests/support/ensure_copy.py; tests/support/make_binary.py; tests/support/manifest_scope.py

make check on 2026-12-17 passed. The engine allows writing only below .runs/ and sets TMPDIR there. Tests that call the module ensure on a target in their temporary folder run a copy of skills/ from that folder (ensure_copy), so the plugin root ensure sees is not an ancestor of the target; no shipped module holds a path rule for this. Tests that assert an empty stderr of make use a real make binary (make_binary) instead of the xcrun shim of /usr/bin/make, which writes a cache outside the sandbox; where no candidate exists the first make of the path is used. One assertion of unit/messages/test_base hides manifests above its temporary folder (manifest_scope). No assertion was weakened or skipped.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Individual tests not read; tests run through the engine on 2026-12-17 (make check passed); strength of the tests is not judged.

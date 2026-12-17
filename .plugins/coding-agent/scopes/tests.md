# tests

Describes the test layout as tests/README.md states it; the tests themselves were not read.

- status: approved

<a id="test-layers"></a>
## Tests are grouped into unit, integration, contracts, native and behavior

- status: approved
- realised: yes
- evidence: tests/README.md

tests/README.md sorts tests into unit and integration per area, contracts for the shipped files, native for a real external tool and behavior with a real model; fixtures and support hold only data and helpers.

<a id="default-run"></a>
## make test runs unit, integration and contracts only

- status: approved
- realised: yes
- evidence: tests/README.md

make test never runs the native or behavior layers; behavior tests start a model, may consume credits and run only on explicit request.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Individual tests and run_tests.py not read; tests not run; strength of the tests is not judged.

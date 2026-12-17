# General Coding Rules

These rules apply to every development assignment, regardless of the programming language.

## Architecture and Responsibilities

Modules and tests have clearly delimited, cohesive responsibilities. New requirements must not
extend existing files with functionally independent tasks. Concrete component boundaries are
determined in the respective assignment; there is neither a rigid line limit nor an obligation
to have one file per function or separate processes.

Domain components control flows and make domain decisions. Technical capabilities such as file
management, sandbox and process execution are provided by delimited components and passed to
the calling logic as explicit dependencies (dependency injection). The domain logic uses these
tools instead of implementing their technical details itself. In the test run, for example, the
decision about required protection, the success conditions and the evaluation of the result
remain domain concerns; file access, protection mechanisms and process management belong to
the technical capabilities. The separation must not weaken protection boundaries or success
conditions.

In case of a concrete contradiction with a local architecture rule, name the conflict with its
location and ask for a decision; do not silently override the local rule. Continue work that
can be carried out independently. Necessary adjustments in the commissioned area are part of
the assignment; only propose independent restructurings and do not implement them
automatically.

## Folder Structure

Files are grouped into folders by responsibility, so that the responsibility is recognizable
from the path. No catch-all folder that keeps growing with independent tasks. The respective
repository defines the concrete folder names.

## Texts for People

Text that a person reads is data, not code: it is kept separate from the logic that selects it.

In every language, program logic contains no fixed message. Meant is every text the logic
produces, wherever the string is written, in a function or in a constant it uses.

- Page content is not meant and stays where the project keeps it: text in HTML, the content of
  page templates such as Astro including titles, alt texts and frontmatter values, and Markdown.
  A message that a function or script in such a file produces, such as an error or validation
  message, is meant.
- Identifiers and formats may stay in the code. Expected values and test fixtures are exempt.
- Texts stand in data files, each with a key and named placeholders. Every text reaches the
  program through the project's helper or message module; where the project has none, the change
  creates it. Sentences are not assembled in code.

## Test Types and Test Boundaries

Tests lie in one folder per kind below `tests/`: `unit` checks a delimited rule, `integration`
checks the interplay across real interfaces, `contracts` checks agreed interfaces and file
formats, `external` and `model` are reserved names (how they run is not defined here). E2E is
no folder: it is a term for a check of a user flow in the intended host, and its tests lie under
`external` or `model`. Language, process start or the number of temporary folders alone do not
determine the kind.

The test boundary follows the acceptance criterion: if it requires a real interplay, at least
one piece of evidence must actually pass through this interface. A mock of the response to be
checked there only proves its processing; it does not replace this evidence. For a delimited
decision rule, a unit test with simulated inputs can be sufficient. Name which parts run for
real and which are replaced. A technical blockage may lead to narrower, honestly declared
partial evidence, but not to silently lowering the acceptance criterion or to switching off
protection boundaries.

Tests and test modules follow the same cohesive responsibilities as the modules. Domain
decision tests may use predetermined results of the passed technical dependencies. Integration
tests check the required real interplay; dependency injection replaces neither this evidence
nor the check of the protection boundaries. Direct file access for setting up and checking
such integration tests is reasonable if it belongs to their delimited responsibility.

Tests never require or check the content of the repository's own productive data. Behaviour,
unit and integration tests run against their own isolated data (a temporary folder or
`tests/fixtures/`). Only pure structure and link checks of the repository's own files are exempt.
Productive data is the content a repository maintains about itself, such as its project
knowledge. Source, configuration and shipped texts are not productive data; tests may read them.

## Test Data

- Data that tests reuse, or that is worth reading as a file, is kept under `tests/fixtures/`, one
  folder per purpose, named after it.
- Data used by a single test is built by that test in the temporary folder of the test framework
  (e.g. pytest `tmp_path`).
- A test never changes a fixture in place; it copies it to its temporary folder first.
- Temporary data: one folder per test, no fixed path such as `/tmp/name`, nothing among tracked
  files, and no test depends on what another left behind.
- Code that builds or loads test data is kept under `tests/support/`.
- Temporary data is created with the temporary-folder facility of the test framework or the
  standard library, which removes it; no hand-written cleanup. Folders of passed tests are removed,
  those of failed tests may be kept for diagnosis, and every kept location has a fixed upper limit.

---
name: docs
description: Create the structure of a repository's documentation in its selected languages, write the generated pages anew and report what is still missing. Writes no texts of its own; findings are warnings.
---

# docs (`/plugin-manager:docs`)

Creates the structure of the documentation, writes the generated pages anew and reports what is still missing. It writes no texts of its own.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares.
- `references/workflow.md` with the rules of this action.
- `../_shared/references/operator-language.md` for the language of everything the person reads, with the repository as the project.
- `../_shared/references/style.md` for how to talk with the person: language, questions, approvals, reports.

## Start

No gate: the repository needs no setup. The target is the current folder or the path the person gave, never this plugin installation. Resolve the operator language, then go on.

## Steps

Follow `references/workflow.md`: languages, the marketplace of a plugin, one command that generates, creates and checks, then its `result_message` as the answer.

## Boundaries

No texts of its own, no questions about missing facts except the marketplace, no failing on findings; it never commits, pushes, publishes or installs.

## Messages

The result is the helper's `result_message`, a complete text shown unchanged and not retold under the message layout. Failures and stops follow `../_shared/references/messages.md` and the standard it names.

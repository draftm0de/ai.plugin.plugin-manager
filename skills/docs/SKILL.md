---
name: docs
description: Create the structure of a repository's documentation in its selected languages, write the generated pages anew and report what is still missing. Writes no texts of its own; findings are warnings.
---

# docs (`/plugin-manager:docs`)

Creates the structure of the documentation, writes the generated pages anew and reports what is still missing. It writes no texts of its own.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares.
- `references/workflow.md` with the rules of this action.
- `../_shared/references/operator-language.md` for the language of everything the person reads. The gate below comes first: while it is closed its finished message applies and nothing is saved (only `setup` saves the language here).

## Start

Follow `../_shared/flows/gate.md` (`setup_state.py gate --action docs`) before writing anything. When the gate is closed, stop as that flow says: the finished stop message of the gate, unchanged, then the question whether to run `/plugin-manager:setup`; this skill writes nothing then.

Only `setup` changes configuration, skeleton files or sync decisions.

## Steps

Follow `references/workflow.md`: languages, one command that generates, creates and checks, then its `result_message` as the answer.

## Boundaries

No texts of its own, no questions about missing facts, no failing on findings; it never commits, pushes, publishes or installs.

## Messages

The result is the helper's `result_message`, a complete text shown unchanged and not retold under the message layout. Failures and stops follow `../_shared/references/messages.md`: two short paragraphs of running text (what could not be done, because of what, what was changed; then the request with the exact way and the call to repeat), no labels, no technical terms.

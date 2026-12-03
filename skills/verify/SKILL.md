---
name: verify
description: Detect plugin or marketplace structure and report production-readiness gaps. Distinguish automated structural checks from unverified host acceptance.
---

# verify (`/plugin-manager:verify`)

Detect plugin or marketplace structure and report production-readiness gaps. Distinguish automated structural checks from unverified host acceptance.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares; the rules of this action are here.
- `../_shared/references/operator-language.md` for the language of everything the person reads, with TARGET as the project. verify is read-only: call the helper without `--set`.

## Start

No gate: first run `python3 -B "../setup/scripts/setup_state.py" status --target "<folder>"`. A pending setup or sync, also `next` = `stop`, is reported as a finding and the checks continue; verify never runs setup.

Ask for paths only if they cannot be determined.

- TARGET comes from the user or current project root, never from this plugin installation. Reject ambiguous roots.
- The kind is detected (`--kind auto`) and never a call argument of the command; an explicit `--kind plugin` or `--kind marketplace` stays possible (`structure.py`, `standards_check.py`). Wrong or ambiguous roots fail with guidance.

## Steps

### Structural checks

Run each check with `--source TARGET` and report every result, also after a failed one:

| Check | For |
| --- | --- |
| `../_shared/scripts/verify/structure.py` (it detects the kind) | plugin and marketplace |
| `../_shared/scripts/standards_check.py` | plugin and marketplace |
| `../_shared/scripts/verify/docs.py` | plugin and marketplace |
| `../_shared/scripts/verify/conventions.py` | plugin |
| `../_shared/scripts/verify/hashes.py` | plugin |

A repository runs the same checks with `make verify`, in its CI and (plugin) before each commit.

A check that finds problems answers with its result and exit 1. A wrong call or an unforeseen failure ends with the finished message on stderr (`../_shared/references/messages.md`, `ARGS_INVALID` for a wrong call): write it unchanged.

### Report

- Report `structure_valid` independently from `local_development.complete`. Missing local checkout mappings on a fresh clone mean local checks are unavailable; they do not invalidate the published structure. Installation requires those checkouts, but verification never installs them.
- Report structural checks separately from host acceptance and unverified remote content.
- `plugin_audit.py` is an internal scaffold/template audit, not the verification entry point.

## Boundaries

- This action is read-only; configuration and repair belong to a separate action. No target code is executed, no repairs or installation occur.
- No repairs, code execution or tests during verify.
- Comparing `SCOPE.md`, source, texts and documentation and resolving contradictions is `/plugin-manager:review` (in Codex: `$plugin-manager:review`); name it, never start it.
- A skeleton is not functional acceptance.

## Messages

Messages to the person (failures, stops, results) follow `../_shared/references/messages.md`: two short paragraphs of running text, shell commands in a code block, (what could not be done, because of what, what was changed; then the request with the exact way and the call to repeat), no labels, no technical terms.

---
name: review
description: Compare a plugin or marketplace repository's SCOPE.md, source, skill texts and documentation, report the contradictions and then lead the person through resolving them. Writes only after the person's yes or answer; runs no target code. For structure checks alone use verify.
---

# review (`/plugin-manager:review`)

Finds contradictions between target, code and texts, then resolves them with the person. Two phases: the comparison writes nothing; the resolution writes only what the person approved.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares; the rules of this action are here.
- `../_shared/references/operator-language.md` for the language of everything the person reads, with TARGET as the project. This skill calls the helper without `--set`.
- `../_shared/references/scope-review.md` in full: how to compare, report and resolve.

## Start

- TARGET comes from the user or the current project root, never from this plugin installation (the installed copy under the host's plugin folder). The working copy of this plugin's own repository can be compared like any project; resolving in it works only when the installed Manager runs (the gate refuses the Manager that runs from that folder). Reject ambiguous roots. Ask for a path only if it cannot be determined.
- The kind is detected by the helpers (`--kind auto`) and never an argument of the call; this skill passes no `--kind` to any helper. Ambiguous roots are rejected.
- No gate before the comparison: run `python3 -B "../setup/scripts/setup_state.py" status --target "<folder>" --plugin plugin-manager`. A pending setup or sync, also `next` = `stop`, is reported as a finding and the comparison continues.

## Steps

### Comparison (writes nothing)

1. Run each structural check with `--source TARGET`: `../_shared/scripts/verify/structure.py`, `../_shared/scripts/standards_check.py`, `../_shared/scripts/verify/docs.py` and for a plugin also `../_shared/scripts/verify/conventions.py` and `../_shared/scripts/verify/hashes.py`.
2. Run `../_shared/scripts/verify/scope.py --source TARGET`. Its `inventory` names every public text, page, source and test and, as `other`, every further public file (message texts, templates, manifests, root configuration); the pointers of `SCOPE.md` are not the limit.
3. A helper that exits 1 with findings has reported a result, not failed. Put an output too large to read at once into a file outside TARGET (the host's temp folder) and read it in parts.
4. Compare, try to refute each finding and report as `scope-review.md` says, with its depth and parts ("Depth and parts"): a partial run states how many requirements it checked and never reports "no findings" alone. With no group named it works through all groups one after another, writes nothing and reports once at the end.

Helper agents only after the person's yes to their cost; without that yes, or on a host without them, work in sequence.

### Resolution (writes after a yes or an answer)

1. With no finding, say so and end.
2. Run `python3 -B "../setup/scripts/setup_state.py" gate --target "<folder>" --plugin plugin-manager --action review --message-language <language of the person's text>`. When it is closed, follow `../_shared/flows/gate.md`, which for this skill leaves the report in place: this skill writes nothing and points to `/plugin-manager:setup` (in Codex: `$plugin-manager:setup`).
3. Read `git status` of TARGET and name the files that already have uncommitted changes. Preserve those changes.
4. Sort every finding into **clear** or **open** (the report does not sort) and lead the person through them as `scope-review.md` says: first show the list of clear changes with their files and ask for one yes for it, then one question at a time for each open finding. The fixed questions use the fixed wording of `python3 -B "../setup/scripts/setup_state.py" questions --target "<folder>"` (R55; question and choices unchanged): `review_start` ends the report, `review_apply` asks for the list of clear changes, `review_tests` asks to run tests. The question per open finding is worded from the finding. Change nothing the person has not approved.
5. Compare the touched findings and their neighbors again. End with: resolved, open and why, changed files, and what was not tested.

## Boundaries

- No code or test of the target is run. Tests run only on the person's separate yes; without a run, changed code is reported as not tested.
- Never commit, push, publish or install.
- Never edit a managed file, and in this plugin's own repository never the managed sources below `skills/_shared/templates/*/sync/` either; name the change for the person to make.
- A review is no product acceptance.

## Messages

Failures and stops follow `../_shared/references/messages.md`: two short paragraphs of running text, shell commands in a code block, (what could not be done, because of what, what was changed; then the request with the exact way and the call to repeat), no labels, no technical terms. The report, the lists and the questions of this skill are not such messages: they take the form of `scope-review.md`, may use headings, lists and tables and name files and lines.

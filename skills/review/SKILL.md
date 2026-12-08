---
name: review
description: Compare a plugin or marketplace repository's SCOPE.md, source, skill texts and documentation, report the contradictions and then lead the person through resolving them. Saves only its report in the ignored folder .project/review/ on its own and writes anything else only after the person's yes or answer; runs no target code. For structure checks alone use verify.
---

# review (`/plugin-manager:review`)

Finds contradictions between target, code and texts, then resolves them with the person. Three parts: the comparison writes nothing into the repository; the stored report (after the comparison, without asking) writes only into the ignored folder `.project/review/`; the resolution writes only what the person approved.

## Read first

- `../_shared/WORKFLOWS.md` for the rules every action shares; the rules of this action are here.
- `../_shared/references/operator-language.md` for the language of everything the person reads, with TARGET as the project. This skill calls the helper without `--set`.
- `../_shared/references/scope-review.md` in full: how to compare, check, report, store and resolve.

## Start

- TARGET comes from the user or the current project root, never from this plugin installation (the installed copy under the host's plugin folder). The working copy of this plugin's own repository can be compared like any project; resolving in it works only when the installed Manager runs (the gate refuses the Manager that runs from that folder). Reject ambiguous roots. Ask for a path only if it cannot be determined.
- The kind is detected by the helpers (`--kind auto`) and never an argument of the call; this skill passes no `--kind` to any helper. Ambiguous roots are rejected.
- No gate before the comparison: run `python3 -B "../setup/scripts/setup_state.py" status --target "<folder>"`. A pending setup or sync, also `next` = `stop`, is reported as a finding and the comparison continues.

## Steps

### Comparison (writes nothing)

0. Ask `review_cost` once, with the wording of `python3 -B "../setup/scripts/setup_state.py" questions --target "<folder>"` unchanged. A yes allows one helper agent per group for the independent check; any other answer, or a host without agents, means checking one after another.
1. Run `python3 -B "../_shared/scripts/review_delta.py" delta --target "<folder>"` as `scope-review.md` ("The changes or everything") says: with `--full` only when the person asked in words to check everything. Its answer says whether to compare only the changes or everything, and why; the set it names is taken unchanged.
2. Run each structural check with `--source TARGET --skill review --message-language <operator language, else the language of the person's text>`: `../_shared/scripts/verify/structure.py`, `../_shared/scripts/standards_check.py`, `../_shared/scripts/verify/docs.py` and for a plugin also `../_shared/scripts/verify/conventions.py` and `../_shared/scripts/verify/hashes.py`.
3. Run `../_shared/scripts/verify/scope.py --source TARGET --skill review --message-language <operator language, else the language of the person's text>`. Its `inventory` names every public text, page, source and test and, as `other`, every further public file (message texts, templates, manifests, root configuration); the pointers of `SCOPE.md` are not the limit.
4. A helper that exits 1 with findings has reported a result, not failed. Put an output too large to read at once into a file outside TARGET (the host's temp folder) and read it in parts.
5. Compare and report as `scope-review.md` says, with its depth and parts ("Depth and parts"), but hold the report back until step 6: a partial run states how many requirements it checked and never reports "no findings" alone. With no group named it works through all groups one after another, writes nothing and reports once at the end.
6. Check every finding independently as `scope-review.md` ("Independent check") says, in every case before anything is shown: read all earlier reports first (`python3 -B "../_shared/scripts/review_report.py" refuted --target "<folder>"` and `carried`, both empty when nothing is stored; list a carried finding again under its number and title unchanged, give a new one a number that `used` does not name), then judge each finding from the cited places and the requirement or standard alone, never from the title, observation, proposal or conclusion. One helper agent per group only after the yes to `review_cost`; otherwise in sequence with the same independence. Report only confirmed and unclear findings and give the number of refuted ones in the header.

### Stored report (after the comparison, without asking)

1. With no finding, say so. Then run the gate (step 2); with the gate open save the report with an empty list of findings (step 3) so that the next check of the changes starts from it, and end.
2. Run `python3 -B "../setup/scripts/setup_state.py" gate --target "<folder>" --action review --message-language <operator language, else the language of the person's text>`. When it is closed, follow `../_shared/flows/gate.md`, which for this skill leaves the report in place: this skill writes nothing and points to `/plugin-manager:setup` (in Codex: `$plugin-manager:setup`).
3. With the gate open, save the report with every finding, refuted ones with their reason, as `scope-review.md` ("Stored report") says: `python3 -B "../_shared/scripts/review_report.py" save --target "<folder>" --input "<draft outside TARGET>" --message-language <operator language, else the language of the person's text>`. It writes only below `.project/review/`; a failure is shown as the helper printed it.

### Resolution (writes after a yes or an answer)

Steps 4 to 6 happen only on a repository whose gate (step 2 above) is open; with a closed gate nothing is changed.

4. Read `git status` of TARGET and name the files that already have uncommitted changes. Preserve those changes.
5. Sort every confirmed finding into **clear** or **open** (the report only carries a first class of each finding; this sorting is made after the report, test gaps included) and lead the person through them as `scope-review.md` says: first show the list of clear changes with their files and ask for one yes for it, then, at the end, one question at a time for each open finding. A managed file or a script of the Manager is changed only on the person's explicit development order for it, and `SCOPE.md` only on the answer to an open finding; otherwise they are only named. The fixed questions use the fixed wording of `python3 -B "../setup/scripts/setup_state.py" questions --target "<folder>"` (R55; question and choices unchanged): `review_start` ends the report, `review_apply` asks for the list of clear changes, `review_tests` asks to run tests. The question per open finding is worded from the finding. Change nothing the person has not approved.
6. Compare the touched findings and their neighbors again. Record each change as `fixed` and each answer as `decided` with `review_report.py set-status`. End with: resolved, open and why, changed files, and what was not tested.

## Boundaries

- No code or test of the target is run. Tests run only on the person's separate yes; without a run, changed code is reported as not tested.
- Never commit, push, publish or install.
- The only write besides the approved changes is the stored report below `.project/review/` of TARGET, through `review_report.py`.
- Edit a managed file, and in this plugin's own repository the managed sources below `skills/_shared/templates/*/sync/`, only on the person's explicit development order for it; otherwise name the change for the person to make.
- A review is no product acceptance.

## Messages

Failures and stops follow `../_shared/references/messages.md` and the standard it names. The report, the lists and the questions of this skill are not such messages: they take the form of `scope-review.md`, may use headings, lists and tables and name files and lines.

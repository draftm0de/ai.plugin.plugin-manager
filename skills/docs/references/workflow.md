# Documentation workflow

The rules of the `docs` action. Paths are relative to `skills/_shared/` unless explicitly rooted elsewhere.

## Action

`docs` creates the structure of the documentation and reports what is missing. It writes no texts of its own: what a person writes is the person's. Whether the documentation gets written is their decision.

## Inputs and boundaries

- Use the requested repository as the output. Ask which only when it cannot be inferred from the current project.
- Never inspect private CVs, state, runs, credentials, `.env` files, ignored test output, or unrelated repositories. Source files are never executed.
- Never write, merge, translate or improve text on a page that exists, apart from the generated pages, which the helper writes.
- Never invent a fact. The only missing fact to ask for is the marketplace of a plugin (step 2); every other one the page states as open and the report names it.

## Workflow

### 1. Languages

- Read `.plugins/plugin-manager/docs/documentation.json` → `documentation.languages` and `documentation.default_language`.
- Honor an explicit user choice, including English only. With no saved policy and no clear instruction, ask with the question `documentation_languages` of `setup_state.py questions` (fixed wording, R55); read `references/languages.md`.

### 2. Marketplace of a plugin

Only for a repository with a `plugin.json`, and only when neither its `extensions` → `io.draftmode.marketplace` nor `.plugins/plugin-manager/local.json` → `marketplace_path` names one: say that the answer is stored in `plugin.json`, then ask the question `marketplace` of `setup_state.py questions`. Suggest a folder next to the repository that holds a `marketplace.json`; without one, ask with no choices. Add `--marketplace "<folder>"` to the command below. Without an answer or a marketplace, run the command without it.

### 3. Generate, create and check

Run this one command, exactly as written. The helper lies in the shared folder, `../../_shared/scripts/documentation.py` relative to this file, not in the folder of this skill:

`python3 -B "<plugin>/skills/_shared/scripts/documentation.py" scaffold --source "<repository>" --output "<repository>" --message-language <operator language>`

Add `--languages` and `--default-language` only for the first run. The command

- writes the generated pages anew: `installation.md`, `concepts.md` and, for a plugin, `skills.md`
- creates missing pages the person writes: `README` and, for a plugin, `skills/<skill>.md`
- records a given marketplace (name and address) in `plugin.json`
- checks the documentation; everything it finds is a warning, never a failure

### 4. Answer

When the answer holds a `question`, files stand where docs writes its own pages and nothing was written. Ask the `question` unchanged with its two `choices` and wait for an actual answer. On the first choice run the same command with `--replace-foreign`; it deletes exactly the listed files. On the second write `declined_message` unchanged and stop.

Otherwise write `result_message` of the answer unchanged as the whole final answer: no added sentences, no closing-summary or next-step card. On a failure follow the message rules instead.

Fix nothing by hand and offer no text. When the person asks for texts afterwards, that is ordinary work outside this action. Never commit, push, publish or install. The answer already names with each open section what belongs into it; add nothing to it.

## Pages

| Page | Plugin | Marketplace |
| --- | --- | --- |
| `README` | by hand: introduction, Quick start, Features per skill | by hand: introduction, Plugins with one `### <plugin>` and a link to its README |
| `installation.md`, `concepts.md` | generated | generated |
| `skills.md` | generated | none |
| `skills/<skill>.md` | by hand | none |

A marketplace has no page per plugin. The headings each page needs are in `../../_shared/scripts/verify/docs.py` (`OUTLINE`, `EXACT_HEADINGS`). Pages of the former structure are reported; nothing is converted or deleted.

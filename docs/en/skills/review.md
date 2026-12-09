# 🛠 :review

[Deutsch](../../de/skills/review.md) | **English**

[Home](../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md) · [Development](../development.md) · [Shared files](../files.md)

## Description

`review` looks for contradictions between `SCOPE.md`, source code, skill texts and documentation and leads you through resolving them. First you get the report. The only thing saved on its own is that report, in the ignored folder `.project/review/`; nothing else changes before your yes. Then it fixes the clear findings after your yes and asks you one by one where it is unsure. It runs no code of your repository and commits nothing.

## Workflow

1. Checks structure and evidence and reports a setup that is still open. Unless you ask for everything in words ("check everything"), it compares only what changed since the last stored report; without a usable report it checks the whole repository, and it says which.
2. Compares requirements, code, skill texts and documentation in parts.
3. Checks every finding again independently, from the cited places and the requirement alone. Refuted findings appear only as a count.
4. Reports the confirmed and unclear findings with their place, a proposal and their size, and saves the report in the ignored folder `.project/review/`.
5. Fixes the clear findings after one yes for the whole list.
6. Asks you about each open finding separately, at the end.
7. Compares the changed places again and says what stays open.

### Questions from the workflow

| Question | What is it? | Mind |
| --- | --- | --- |
| Run /plugin-manager:setup (in Codex: $plugin-manager:setup) now? | The setup is missing or incomplete | You get the report; nothing changes before the setup is done. |
| Shall one helper agent per group check the findings independently? | Start of the run | Each agent costs extra. Without a yes the findings are checked one after another, equally independently. |
| Shall I start resolving the findings? | The report is done | A yes changes nothing, it only starts the resolution. |
| Shall I make these clear changes? | The list with the affected files | A yes covers only this list. |
| What shall count? | An open finding with choices and a recommendation; worded per finding, not fixed | Without an answer it stays open. |
| Shall the tests run? | After changes to code | Without a run, changed code counts as not tested. |

## Example

`/plugin-manager:review` (Codex: `$plugin-manager:review`) before you publish a new version.

## Reads and writes

Reads the public files of the repository. Writes the report into the ignored folder `.project/review/` without asking, and otherwise only what you confirmed or answered; managed files only on your explicit development order. Commits, pushes and publishes nothing.

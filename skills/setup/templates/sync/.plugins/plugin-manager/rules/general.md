# Rules for all code

## Failure and stop messages

- Two short paragraphs of running text: what could not be done, why, and what was already changed (or that nothing was); then how to fix it. No labels, lists or headings.
- A deliberate stop says "was stopped" instead of "could not be completed".
- At most two ways to fix it, in one sentence ("Please either ... or ..."), with exact commands and where to run them. Shell commands stand in one `bash` code block, one per line.
- The cause names the folder or file by its path. No exit codes, JSON field names, script or helper names, no words such as schema, evidence, hash, lock, manifest or migration, and no raw error text.
- A call form is named for both hosts: `/<plugin>:<skill>` (Claude) and `$<plugin>:<skill>` (Codex).
- Write in the saved operator language, else the language of the person's text, else English. German uses "du", other languages their informal form.
- A finished message printed by a script is passed on unchanged: not translated, shortened or extended.

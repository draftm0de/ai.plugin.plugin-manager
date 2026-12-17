# Rules for code that uses the module `messages`

These rules apply where the plugin holds the module `messages`.

## Texts for people

- No text for people in Python code. Texts stand in `skills/_shared/messages/plugin/`, one file per language; what is the same in every language, such as shell commands, in its `neutral.json`.
- Print messages through the module `messages`: read `skills/_plugins/plugin-manager/messages/README.md`.
- A new cause is a new entry with a code in every language, with the same placeholders.
- Raise a failure with a code and facts and let the command frame print it. No script builds the layout or handles its own errors.

## Failure and stop messages

- Two short paragraphs of running text: what could not be done, why, and what was already changed (or that nothing was); then how to fix it. No labels, lists or headings.
- A deliberate stop says "was stopped" instead of "could not be completed".
- At most two ways to fix it, in one sentence ("Please either ... or ..."), with exact commands and where to run them. Shell commands stand in one `bash` code block, one per line.
- The cause names the folder or file by its path. No exit codes, JSON field names, script or helper names, no words such as schema, evidence, hash, lock, manifest or migration, and no raw error text.
- Write in the saved operator language, else the language of the person's text, else English. German uses "du", other languages their informal form.

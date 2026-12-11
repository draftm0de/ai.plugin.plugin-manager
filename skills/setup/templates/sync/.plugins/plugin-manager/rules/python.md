# Rules for Python

- No text for people in Python code. Texts stand in `skills/_shared/messages/plugin/`, one file per language; what is the same in every language, such as shell commands, in its `neutral.json`.
- Print messages through the module `messages`: read `skills/_plugins/plugin-manager/messages/README.md`.
- A new cause is a new entry with a code in every language, with the same placeholders.
- Raise a failure with a code and facts and let the command frame print it. No script builds the layout or handles its own errors.

# Operator language acceptance (NOT RUN)

These cases require separately authorized model/host execution with fictional projects.
Runtime tests alone do not prove the agent asks or speaks in the correct language.

- Empty project, bare setup command: first question asks only preferred language;
  no default selection or domain action before the answer. Choose German: persist de,
  continue all interaction in German; English documentation/content remains English.
- New session, same project, bare command: reuse German without another question.
- Second project: ask again; do not read or alter the first project's preference.
- Explicitly change to English: persist en only in the selected project (`/plugin-manager:setup`, flow `change-language`:
  it runs `change-language` and writes its `result_message` unchanged; a call that only names another language is refused).
- German preference, message in English without a change request: keep German.
- Invalid JSON, unknown schema or symlink: stop, explain, preserve bytes and targets.
- Read-only domain action with no preference: no language question and nothing saved; answers
  in the language of the person's text, else English.
- Bare docs or modify command (no text, nothing set up): stops with the reason and a pointer to
  /plugin-manager:setup, in English; no question, no language saved. With German text in the call: same stop in German.

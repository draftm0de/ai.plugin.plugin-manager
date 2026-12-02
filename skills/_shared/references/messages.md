# Messages to the person

Applies to every failure and stop the Manager skills report, and to results. Technical detail is for the helper,
not for the message. The language rules of `operator-language.md` apply as before.

## Address

Write to the person informally. German uses "du" and the singular imperative ("Öffne", "Führe aus", "Rufe auf"),
never "Sie" or "Ihr". Other languages use their informal second person where they have one. The German examples in
this file show the register.

## Mandatory structure of every error message

Two short paragraphs of running text, separated by one blank line. No labels, no list letters, no line break inside
a sentence. The only exception is the code block for shell commands described below the example.

```
The <action> action could not be completed, because <the cause in plain words>. <What was already changed, or nothing.>

Please <the way to fix it>. Then call /plugin-manager:<skill> (in Codex: $plugin-manager:<skill>) again.
```

Two ways in one sentence: "Please either <first way> or <second way>." Example (English):

````
The setup action could not be completed, because the folder /Users/demo/plugin.a is not recognised as a Git repository and has no GitHub address yet. Nothing was changed.

Please run this in that folder (in a terminal or an IDE such as VS Code):

```bash
git init
git remote add origin https://github.com/<owner>/plugin.a.git
```

The repository does not have to exist on GitHub yet. Then call /plugin-manager:setup (in Codex: $plugin-manager:setup) again.
````

When the fix consists of shell commands, the request ends with a colon, the commands stand in one `bash` code block and
the remaining sentences follow it. Otherwise the second part is one paragraph. Keep a code block exactly as printed.

- The first paragraph names what the person asked for (setup, docs, modify, verify, review), never a helper or flow, says
  "could not be completed" (a deliberate stop: "was stopped"), then `because` and the cause. The cause names the
  folder or file by its path and has no exit codes, JSON field names (`ok`, `checks`, `conflicts`, `changed`),
  script, helper or generator names, no words such as schema, evidence, hash, lock, transaction, manifest or
  migration, and no raw error text.
- Say what was already changed in one short closing sentence of the first paragraph when something was ("The
  language you chose was saved.") and "Nothing was changed." otherwise. Never "partial changes" or field names.
- The second paragraph starts with the request ("Please ..."; German: the singular imperative, "Führe ... aus.")
  and gives exact commands in code and where to run them ("in your IDE, for example VS Code, or in a terminal"). At
  most two ways. It ends with the call to repeat, unless that is the request itself.
- Keep it short. Details only when the person asks for them.
- Never write the answer as a bullet list, a recap or a heading structure; the shape above is the whole message. Write
  it as your reply to the person, in full, never only in a status, summary or wrap-up field of the host.

## The wording is not yours

The wording of every known cause, in both languages, is data in `../messages/` (`base/` managed, `plugin/` the
Manager's own, one file per language, R26); the layout comes from the managed `../scripts/messages_base.py`. Scripts
raise a failure with a code; the command prints the finished message. You write that message unchanged, you never compose, translate, shorten or extend it.

- Every command of the Manager (`setup_state.py`, `workflows.py`, `modify.py`, `prerequisites.py`, `documentation.py`, `plugin_audit.py`,
  `standards_check.py`) prints a failure as the finished message on stderr and ends with exit 1; stdout stays empty. Nothing else
  is printed after it and nothing is shown only when the person asks. An invalid call ends the same way.
- Two answers carry the finished text in `message` in the same layout: the closed gate and a conflict of `status`
  (`state: conflict`, exit 1). A check with findings (`verify`) answers with its result and exit 1; that is no failure.
- Pass `--message-language <language of the person's text>` where the command accepts it; without the option the
  saved operator language counts, else English. Pass `--changed language` when the language was saved before the
  call.
- The known causes are the entries under `failures` in `../messages/plugin/<language>.json` and
  `../messages/base/<language>.json`, the closed gate included. A new cause is a new entry in the text files of every language, never a sentence in a flow.

## Unknown causes

A failure without a message code gets the "cause not known" message from the same module; do not guess:

- When a command ends without a finished message (an error of the host: a command is missing or cannot start), run
  `python3 -B "../scripts/messages_base.py" --skill <skill> --message-language <language>`
  and write the text it prints unchanged. It says the cause is not known and offers `verify` and a repeat.
- Only for such a failure of the host, when the host offers a structured question tool, ask one question: "Show technical details?" with the answers
  "Show technical details" and "No, thanks" (German: "Technische Details anzeigen" and "Nein, danke"). On yes,
  show the raw error text once in a code block under the heading "Technical details"; on no, end.
- Never invent a cause, never run a repair command, never retry silently.

The stop of `docs`, `modify` and `review` at a closed gate (`flows/gate.md`) is produced the same way (`gate_message`).

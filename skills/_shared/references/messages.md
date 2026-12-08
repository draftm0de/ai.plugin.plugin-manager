# Messages to the person

Applies to every failure and stop the Manager skills report, and to results. The layout, the address, the call forms and
the rules for the cause and for what was changed are the standard `../templates/plugin/sync/docs/standards/messages.md`
(the copy the installed Manager always carries; in a plugin repository the same file stands at
`docs/standards/messages.md`). Read it before you report a failure or stop. This file does not repeat it and adds only
what the Manager does with it. The language rules of `operator-language.md` apply as before.

Write every message as your reply to the person, in full, never only in a status, summary or wrap-up field of the host.

## The wording is not yours

The wording of every known cause, in both languages, is data in `../messages/` (`base/` managed, `plugin/` the
Manager's own, R26); the layout comes from the managed `../scripts/messages_base.py`. Scripts raise a failure with a
code; the command prints the finished message. You write that message unchanged, you never compose, translate, shorten
or extend it.

- Every command of the Manager (`setup_state.py`, `workflows.py`, `modify.py`, `prerequisites.py`, `documentation.py`, `plugin_audit.py`,
  `standards_check.py`) prints a failure as the finished message on stderr and ends with exit 1; stdout stays empty. Nothing else
  is printed after it and nothing is shown only when the person asks. An invalid call ends the same way.
- Two answers carry the finished text in `message` in the same layout: the closed gate and a conflict of `status`
  (`state: conflict`, exit 1). A check with findings (`verify`) answers with its result and exit 1; that is no failure.
- Pass `--message-language <operator language, else the language of the person's text>` where the command accepts it;
  without the option the saved operator language counts, else English. Pass `--changed language` when the language was saved before the
  call.
- The known causes are the entries under `failures` in `../messages/plugin/<language>.json` and
  `../messages/base/<language>.json`, the closed gate included. A new cause is a new entry in the text files of every language, never a sentence in a flow.

## Unknown causes

A failure without a message code gets the "cause not known" message from the same module; do not guess:

- When a command ends without a finished message (an error of the host: a command is missing or cannot start), run
  `python3 -B "../scripts/messages_base.py" --skill <skill> --message-language <language>`
  and write the text it prints unchanged. It says the cause is not known and offers `verify` and a repeat.
- Only for such a failure of the host, or after the `message` of a `status` conflict that carries a `reason`, when the host offers a structured question tool, ask the question `technical_details` with the wording of
  `python3 -B "../../setup/scripts/setup_state.py" questions --target "<folder>"` unchanged. On yes,
  show the raw error text (for a conflict the field `reason`) once in a code block under the heading "Technical details"; on no, end.
- Never invent a cause, never run a repair command, never retry silently.

The stop of `docs`, `modify` and `review` at a closed gate (`flows/gate.md`) is produced the same way (`gate_message`).

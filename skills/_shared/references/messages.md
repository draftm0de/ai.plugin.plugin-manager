# Messages to the person

Applies to every failure and stop the Manager skills report, and to results. The layout, the address, the call forms and
the rules for the cause and for what was changed are in `message-standard.md`. Read it before you report a failure or
stop. The language rules of `operator-language.md` apply as before.

Write every message as your reply to the person, in full, never only in a status, summary or wrap-up field of the host.

## The wording is not yours

The wording of every known cause, in both languages, is data in `../messages/`, `../../_plugins/plugin-manager/messages/texts/` and
`../../_plugins/plugin-manager/ensure/texts/`; the layout comes from `../../_plugins/plugin-manager/messages/base.py`. Scripts raise a failure with a code; the command prints the finished message. You write
that message unchanged, you never compose, translate, shorten or extend it.

- Every command of the Manager prints a failure as the finished message on stderr and ends with exit 1; stdout stays
  empty. Nothing else is printed after it. An invalid call ends the same way.
- A check with findings (`verify`) answers with its result and exit 1; that is no failure.
- Pass `--message-language <operator language, else the language of the person's text>` where the command accepts it;
  without the option the saved operator language counts, else English. Pass `--changed language` when the language was
  saved before the call.
- A new cause is a new entry in the text files of every language, never a sentence in a flow.

## Unknown causes

A failure without a message code gets the "cause not known" message from the same module; do not guess:

- When a command ends without a finished message (an error of the host: a command is missing or cannot start), run
  `python3 -B "../../_plugins/plugin-manager/messages/base.py" --skill <skill> --message-language <language>`
  and write the text it prints unchanged. It says the cause is not known and offers `verify` and a repeat.
- Only for such a failure of the host, when the host offers a structured question tool, ask the question
  `technical_details` with the wording of
  `python3 -B "../../setup/scripts/setup_state.py" questions --target "<folder>"` unchanged. On yes, show the raw error
  text once in a code block under the heading "Technical details"; on no, end.
- Never invent a cause, never run a repair command, never retry silently.

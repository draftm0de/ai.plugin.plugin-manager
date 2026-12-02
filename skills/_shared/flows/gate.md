# Gate: state check before a writing skill

Used by `docs` and `modify` before they prepare or write anything, and by `review` after its report and before its first write. Only `setup` brings a repository into the configured state; the gate never does.

1. Determine the explicitly selected folder (user input or current project). Never the installed plugin directory.
2. Run `python3 -B "../../setup/scripts/setup_state.py" gate --target "<folder>" --plugin plugin-manager --action <docs|modify|review> --message-language <language of the person's text>` (JSON, writes nothing, needs no Git, origin or marketplace). When the command itself cannot run (an error of the host), write the text of `python3 -B "../scripts/messages_base.py" --skill <docs|modify|review> --message-language <language of the person's text>` unchanged (`../references/messages.md`).
3. `ready: true` (exit 0): continue with the skill.
4. `ready: false` (exit 1): stop and write `message` from the answer unchanged, nothing else (`review` has already given its report; that stays). It is finished text from the helper (`../references/messages.md`, R26), in the language you passed with `--message-language` (the language of the person's text in this call; leave the option out for a bare command: the saved operator language counts, else English). Do not translate, shorten or reword it. `detail` (technical, may be empty) is shown only when the person asks. Store nothing, never guess a language from files or paths (the operator language belongs to `setup`), do not run any setup, sync or configuration flow yourself and do not retry. The skill writes nothing and prepares nothing.
5. Then, when the host offers a structured question tool, ask exactly one question with exactly two answers (English: "Run /plugin-manager:setup (in Codex: $plugin-manager:setup) now?" with "Yes, run it" and "No, stop"; German: "Soll ich /plugin-manager:setup (in Codex: $plugin-manager:setup) jetzt ausführen?" with "Ja, ausführen" and "Nein, abbrechen"; another language translates them). Without such a tool ask nothing: the two lines are the whole answer.
   - Yes: hand over to the skill `setup` (`/plugin-manager:setup`) and end. Its dialogue runs the open flow; the original action does not continue by itself, the person calls it again afterwards. The gated skill still writes nothing.
   - No, a dismissed or unanswered question: end without any further step and do not ask again in this call.

`next` is one of `stop` (technical conflict), `language`, `configure`, `skeleton`, `sync`; `ready` is never an open state. An accepted deviation of a managed file does not close the gate (`ready` stays true). The gate is not product acceptance.

`verify` does not use the gate: it continues and reports a pending setup or sync as a finding. `review` does the same for its comparison and asks the gate only before resolving.

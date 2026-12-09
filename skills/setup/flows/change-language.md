# Flow: change the operator language

Used only when the person explicitly asks to change the operator language of this project ("switch to English", "use German from now on", "change the operator language"). The state loop never routes here, and writing a message in another language is no such request (`../../_shared/references/operator-language.md`). It runs after the language gate of the entry, so a language is already saved; the working folder is the selected project, and only that project's preference changes. Content and documentation languages stay independent and are not touched.

1. Run `status` (see `entry.md`). When `next` is `language`, no language is saved yet: follow `language.md` instead; there is nothing to change.
2. Take the language the person named. When none was named, ask alone for it with the question `language` of `python3 -B "<helper>" questions --target "<folder>"`, unchanged (R55), and wait for an actual answer; a preselected option or silence is no answer. The request that names the language is the order: ask nothing more before the write.
3. Run `python3 -B "<helper>" change-language --target "<folder>" --language <tag>`. It validates the tag and every file it touches first, writes only `.project/operator.json` and writes nothing when the language is already saved.
4. On exit 1 write the text the command printed on stderr unchanged (`../../_shared/references/messages.md`) and stop. On success write the `result_message` unchanged, nothing else, and use the new language from now on; run no further flow.

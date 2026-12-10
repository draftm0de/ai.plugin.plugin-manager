# Flow: operator language

Used when the project has no saved operator language yet. No plugin.json is needed.

1. Ask alone which operator language the person prefers: ask `language`, with the wording and the choices of `python3 -B "<helper>" questions --target "<folder>"` unchanged (R55; no language is known yet, so the catalogue gives it in both languages). Use the host question tool if available, otherwise one chat message; another language may be answered freely, and wait for an actual answer. A language the person already named explicitly for this project counts. A preselected option, silence, or anything inferred from files, names or these instructions does not.
2. Save it: `python3 -B "<helper>" language --target "<folder>" --language <tag>`. The helper ensures the rule `/.plugins/operator.json` in `.gitignore` and stores the language.
3. Check the exit code. On exit 1 write the text the command printed on stderr unchanged (`../../_shared/references/messages.md`) and stop; it is the finished message and the command printed no answer.
4. On success use the language from now on and go on with the flow that sent you here.

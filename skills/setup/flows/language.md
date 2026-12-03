# Flow: operator language

Used when `status` says `next: language`. No plugin.json is needed.

1. Ask alone which operator language the person prefers, with exactly this wording because no language is known yet (R55): "Welche Bediensprache soll ich verwenden? Ich speichere sie in .project/operator.json und ergänze dafür .gitignore. / Which operator language should I use? I will save it in .project/operator.json and add rules for it to .gitignore." with the choices "Deutsch" and "English" (host question tool if available, otherwise one chat message; another language may be answered freely) and wait for an actual answer. A language the person already named explicitly for this project counts. A preselected option, silence, or anything inferred from files, names or these instructions does not.
2. Save it: `python3 -B "<helper>" language --target "<folder>" --language <tag>`. The helper checks all conflicts first, ensures the exact rules `/.project/operator.json` and `/.project/review/` in `.gitignore`, then stores the language through `operator_language.py`.
3. Check the exit code. On exit 1 write the text the command printed on stderr unchanged (`../../_shared/references/messages.md`) and stop; it is the finished message and the command printed no answer.
4. On success run `status` again (see `entry.md`). Use the language from now on.

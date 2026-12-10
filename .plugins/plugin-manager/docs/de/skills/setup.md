# 🛠 :setup

**Deutsch** | [English](../../en/skills/setup.md)

[Start](../../../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md)

## Beschreibung

Hier beginnst du. In einem leeren, geklonten Repository legt `setup` ein neues Plugin oder einen neuen Marketplace mit wenigen Dateien an. In einem bestehenden Plugin ergänzt es nur, was fehlt. Eigene Dateien ersetzt es nicht; nur den Ordner `skills/_plugins/plugin-manager/ensure/`, den der Plugin Manager pflegt, bringt es auf seinen Stand. Du kannst es jederzeit erneut aufrufen.

## Ablauf

Welchen Weg `setup` nimmt, entscheidet der Ordner. Liegt dort schon ein Marketplace, gibt es nichts zu tun.

### Neues Repository

Der Ordner hat noch keine `plugin.json` und keine `marketplace.json`.

1. Sprache klären.
2. Git-Repository und GitHub-Adresse (`origin`) prüfen; fehlt etwas, nennt `setup` die Befehle und hört auf.
3. Fragen, ob es ein Plugin oder ein Marketplace wird.

Bei einem **Plugin** folgen vier Blöcke, jeder mit einer kurzen Einleitung:

1. **Dein Plugin:** Name, Anzeigename, Herausgeber, Beschreibung und, wenn du einen hast, der Marketplace.
2. **Lizenz:** was andere mit deinem Plugin dürfen.
3. **Erster Skill:** wenn du gleich einen willst, sein Name und ein Satz, was er tut. Sonst legst du ihn später mit `skill` an. Geschrieben werden danach `plugin.json`, `.claude-plugin/plugin.json`, der Skill, `.gitignore`, die Lizenz und der Eintrag im Marketplace.
4. **Begleitdateien:** `AGENTS.md`, `CLAUDE.md`, ein Icon und `skills/_plugins/plugin-manager/ensure/`, nach deinem Ja.

Bei einem **Marketplace** fragt es nach Name, Anzeigename und Herausgeber und schreibt `marketplace.json`, die Kataloge für Claude und Codex und `.gitignore`.

Committet wird nichts.

### Bestehendes Plugin

Der Ordner hat eine `plugin.json`.

1. Sprache klären, falls noch keine gespeichert ist.
2. Nennen, was fehlt, und nach deinem Ja schreiben:
   - `AGENTS.md`: gibt es sie nicht, wird sie mit wenigen Arbeitsregeln angelegt.
   - `CLAUDE.md`: gibt es sie nicht, wird sie angelegt; sie verweist nur auf `AGENTS.md`.
   - `assets/icon.png`: gibt es kein Icon, wird ein Platzhalter angelegt, den du durch dein eigenes ersetzt.
   - Ein Abschnitt des Plugin Managers in `AGENTS.md`, zwischen `<!-- plugin:plugin-manager -->` und `<!-- /plugin:plugin-manager -->`. Von `AGENTS.md` hält `setup` nur diesen Abschnitt aktuell.
   - `skills/_plugins/plugin-manager/ensure/`: damit legt dein Plugin selbst an, was seine Skills brauchen, auch ohne installierten Plugin Manager. Der Ordner enthält `ensure.py`, `messages_base.py`, `runtime_context.py` und in `texts/` deren Meldungen. Er wird im Plugin Manager gepflegt: Weicht eine Datei ab, ersetzt `setup` sie nach deinem Ja, und eigene Änderungen darin gehen verloren. Eigene Texte legst du in `skills/_shared/messages/plugin/` ab (`de.json`, `en.json`, bei Bedarf `neutral.json`); `skills/_shared/` gehört dir, dort schreibt der Plugin Manager nichts. Eigene Vorlagen liegen in `skills/_shared/templates/`.
3. Hat dein Plugin noch keine Lizenz, danach fragen, bei MIT auch nach Jahr und Rechteinhaber. Geschrieben werden `LICENSE`, der Eintrag in `plugin.json` und `.plugins/plugin-manager/docs/license.md`. Mit „Später entscheiden“ wird nichts geschrieben.
4. Kurz melden, was geschrieben wurde oder dass nichts gefehlt hat.

### Fragen aus dem Ablauf

`setup` fragt nur, was es nicht selbst wissen kann, und immer mit denselben Worten.

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Welche Bediensprache soll ich verwenden? Ich speichere sie in .plugins/operator.json und ergänze dafür .gitignore. | In welcher Sprache der Plugin Manager mit dir spricht | Nur für dich, wird nicht committet. |
| Plugin oder Marketplace? | Ein Plugin ist das Paket mit Skills, ein Marketplace das Verzeichnis, aus dem man installiert | Lege zuerst den Marketplace an, dann die Plugins. |
| Wie lautet der technische Name? | Die Kennung, zum Beispiel in `/name:skill` | Kleinbuchstaben, Ziffern und Bindestriche. Mit `modify` änderbar. |
| Wie lautet der Anzeigename? | Der lesbare Name | Mit `modify` änderbar. |
| Wer ist der Herausgeber? | Wer das Plugin oder den Marketplace veröffentlicht | Ist sichtbar. |
| Was tut das Plugin, in ein bis zwei Sätzen? | Die Beschreibung, die auch im Marketplace steht | „Noch offen“ ist erlaubt. |
| In welchen Marketplace gehört das Plugin? | Der Marketplace-Ordner, in den das Plugin eingetragen wird | Er liegt geklont auf deinem Rechner. Du kannst auch ohne weitermachen. |
| Welche Lizenz? | Was andere mit deinem Code dürfen | MIT erlaubt fast alles. Für eine andere Lizenz brauchst du ihren vollständigen Text. „Später entscheiden“ heißt: Es sind noch keine Rechte erteilt. |
| Welches Jahr steht im Copyright? (nur MIT) | Das Jahr im Copyright-Vermerk | |
| Wer ist Rechteinhaber? (nur MIT) | Wem die Rechte gehören | Das kann jemand anderes sein als der Herausgeber. |
| Nächster Schritt: ersten Skill anlegen? | Ob gleich ein Skill dazukommt | Mit „Nein, später“ legst du ihn mit `skill` an. |
| Wie soll der Skill heißen? | Der Name des ersten Skills | Kleinbuchstaben, Ziffern und Bindestriche. |
| Was tut der Skill, in einem Satz? | Seine Beschreibung | Was er wirklich tut, schreibst du in seine `SKILL.md`. |

## Beispiel

`/plugin-manager:setup` (Codex: `$plugin-manager:setup`) in einem leeren, geklonten Repository oder in deinem bestehenden Plugin.

## Liest und schreibt

Liest den Ordner und seine Git-Adresse. Schreibt nur die oben genannten Dateien und die gespeicherte Sprache; im ausgewählten Marketplace dessen Eintrag, Kataloge und die Notiz, wo das Plugin auf deinem Rechner liegt.

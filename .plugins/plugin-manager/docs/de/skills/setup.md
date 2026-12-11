# 🛠 :setup

**Deutsch** | [English](../../en/skills/setup.md)

[Start](../../../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md)

## Beschreibung

Hier beginnst du. In einem leeren, geklonten Repository legt `setup` ein neues Plugin oder einen neuen Marketplace mit wenigen Dateien an. In einem bestehenden Plugin oder Marketplace ergänzt es nur, was fehlt. Eigene Dateien ersetzt es nicht; nur die Ordner `skills/_plugins/plugin-manager/`, `.plugins/plugin-manager/rules/` und `.plugins/plugin-manager/tools/` sowie die Datei `.plugins/plugin-manager/make.mk`, die der Plugin Manager pflegt, bringt es auf seinen Stand. Du kannst es jederzeit erneut aufrufen.

## Ablauf

Welchen Weg `setup` nimmt, entscheidet der Ordner.

### Neues Repository

Der Ordner hat noch keine `plugin.json` und keine `marketplace.json`.

1. Sprache klären.
2. Git-Repository und GitHub-Adresse (`origin`) prüfen; fehlt etwas, nennt `setup` die Befehle und hört auf.
3. Fragen, ob es ein Plugin oder ein Marketplace wird.

Bei einem **Plugin** folgen vier Blöcke, jeder mit einer kurzen Einleitung:

1. **Dein Plugin:** Name, Anzeigename, Herausgeber, Beschreibung und, wenn du einen hast, der Marketplace.
2. **Lizenz:** was andere mit deinem Plugin dürfen.
3. **Erster Skill:** wenn du gleich einen willst, sein Name und ein Satz, was er tut. Sonst legst du ihn später mit `skill` an. Geschrieben werden danach `plugin.json`, `.claude-plugin/plugin.json`, der Skill, `.gitignore`, die Lizenz und der Eintrag im Marketplace.
4. **Begleitdateien:** `AGENTS.md`, `CLAUDE.md`, ein Icon, die Module in `skills/_plugins/plugin-manager/`, die Regeln in `.plugins/plugin-manager/rules/` und die Make-Targets mit dem `Makefile`, nach deinem Ja.

Bei einem **Marketplace** fragt es nach Name, Anzeigename und Herausgeber und schreibt `marketplace.json`, die Kataloge für Claude und Codex und `.gitignore`. Danach folgen die Make-Targets wie bei einem bestehenden Marketplace.

Committet wird nichts.

### Bestehendes Plugin

Der Ordner hat eine `plugin.json`.

1. Sprache klären, falls noch keine gespeichert ist.
2. Nennen, was fehlt, und nach deinem Ja schreiben:
   - `AGENTS.md`: gibt es sie nicht, wird sie mit wenigen Arbeitsregeln angelegt.
   - `CLAUDE.md`: gibt es sie nicht, wird sie angelegt; sie verweist nur auf `AGENTS.md`.
   - `assets/icon.png`: gibt es kein Icon, wird ein Platzhalter angelegt, den du durch dein eigenes ersetzt.
   - Ein Abschnitt des Plugin Managers in `AGENTS.md`, zwischen `<!-- plugin:plugin-manager -->` und `<!-- /plugin:plugin-manager -->`. Er verweist unter anderem auf die Regeln. Von `AGENTS.md` hält `setup` nur diesen Abschnitt aktuell.
   - `skills/_plugins/plugin-manager/`: zwei Module, die auch ohne installierten Plugin Manager arbeiten. `ensure/` legt an, was die Skills deines Plugins brauchen. `messages/` gibt deine Meldungen in einem einheitlichen Aufbau aus; `ensure` benutzt es selbst. Wie man sie verwendet, steht in der `README.md` jedes Moduls. Die Module werden im Plugin Manager gepflegt: Weicht eine Datei ab, ersetzt `setup` sie nach deinem Ja, und eigene Änderungen darin gehen verloren. Eigene Texte legst du in `skills/_shared/messages/plugin/` ab (`de.json`, `en.json`, bei Bedarf `neutral.json`); `skills/_shared/` gehört dir, dort schreibt der Plugin Manager nichts. Eigene Vorlagen liegen in `skills/_shared/templates/`.
   - `.plugins/plugin-manager/rules/`: Regeln für den Code deines Plugins, `general.md` gilt immer, `python.md` für Python. Fehlt der Ordner und sind die Module schon aktuell, legt `setup` ihn ohne Rückfrage an; fehlt auch an den Modulen etwas oder weicht es ab, fragt es einmal für beides. Weichen vorhandene Regeln ab, fragt es, bevor es sie ersetzt. Bei Nein bleibt alles, wie es ist, und der nächste Aufruf fragt wieder.
   - `.plugins/plugin-manager/make.mk` und `.plugins/plugin-manager/tools/`: Make-Targets, die auch ohne installierten Plugin Manager laufen, zum Beispiel in der CI (Python 3.10 oder neuer). `make sync` erzeugt die Metadaten aus `plugin.json`, `make check` prüft sie, `make verify` prüft Aufbau und Dokumentation. Für sie gilt bei Rückfragen dasselbe wie für die Regeln.
   - Im `Makefile` ein Abschnitt zwischen `# plugin:plugin-manager` und `# /plugin:plugin-manager` mit der Zeile `-include .plugins/*/make.mk`. Fehlt das `Makefile`, wird es angelegt; `make` ohne Target nennt dort nur die Targets und schreibt nichts. In einem vorhandenen `Makefile` bleibt alles außerhalb des Abschnitts unverändert, auch was `make` ohne Target ausführt. Ein eigenes Rezept für `sync`, `check` oder `verify` darf bleiben: `make` führt dein Rezept und das des Plugin Managers aus. Nur wenn dein `Makefile` ein Rezept für ein Target mit der Endung `-plugin-manager` hat, etwa `check-plugin-manager`, oder eine Doppelpunkt-Regel wie `check::`, ändert `setup` es nicht und nennt dir den Konflikt, weil `make` sonst ein Rezept verwerfen oder abbrechen würde. Gib dem Target dann einen anderen Namen beziehungsweise schreibe die Regel mit nur einem Doppelpunkt und rufe `setup` erneut auf.
3. Hat dein Plugin noch keine Lizenz, danach fragen, bei MIT auch nach Jahr und Rechteinhaber. Geschrieben werden `LICENSE`, der Eintrag in `plugin.json` und `.plugins/plugin-manager/docs/license.md`. Mit „Später entscheiden“ wird nichts geschrieben.
4. Kurz melden, was geschrieben wurde oder dass nichts gefehlt hat.

### Bestehender Marketplace

Der Ordner hat eine `marketplace.json` und keine `plugin.json`.

1. Sprache klären, falls noch keine gespeichert ist.
2. Make-Targets ergänzen. Sie laufen auch ohne installierten Plugin Manager (Python 3.10 oder neuer):
   - `.plugins/plugin-manager/make.mk` und `.plugins/plugin-manager/tools/`. Fehlen sie, legt `setup` sie ohne Rückfrage an. Weichen sie ab, ersetzt es sie erst nach deinem Ja; eigene Änderungen darin gehen verloren.
   - Im `Makefile` der Abschnitt mit der Zeile `-include .plugins/*/make.mk`, wie beim Plugin. Eigene Rezepte für `sync`, `check`, `verify` und `install-local` dürfen bleiben; einen Konflikt gibt es nur in denselben Fällen wie beim Plugin.
3. Kurz melden, was geschrieben wurde oder dass nichts gefehlt hat.

Alles, was ein Plugin für seine Skills braucht, bekommt ein Marketplace nicht.

| Befehl | Was er tut |
| --- | --- |
| `make sync` | erzeugt die Kataloge für Claude und Codex aus `marketplace.json` |
| `make check` | prüft, ob die Kataloge aktuell sind |
| `make verify` | prüft Aufbau und Dokumentation |
| `make install-local` | baut aus deinen lokalen Plugin-Ordnern Pakete und installiert sie als eigenen Entwicklungs-Marketplace. `TARGET=codex` wählt Codex, `DRY_RUN=1` baut nur die Pakete. Wo die Ordner liegen, steht in `.local/marketplace.json`, zum Beispiel `{"sources": {"mein-plugin": "../mein-plugin"}}`. |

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

`/plugin-manager:setup` (Codex: `$plugin-manager:setup`) in einem leeren, geklonten Repository, in deinem bestehenden Plugin oder in deinem Marketplace.

## Liest und schreibt

Liest den Ordner und seine Git-Adresse. Schreibt nur die oben genannten Dateien und die gespeicherte Sprache; im ausgewählten Marketplace dessen Eintrag, Kataloge und die Notiz, wo das Plugin auf deinem Rechner liegt.

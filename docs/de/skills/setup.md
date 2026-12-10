# 🛠 :setup

**Deutsch** | [English](../../en/skills/setup.md)

[Start](../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md) · [Entwicklung](../development.md) · [Gemeinsame Dateien](../files.md)

## Beschreibung

Hier beginnst du. In einem leeren, geklonten Repository legt `setup` ein neues Plugin oder einen neuen Marketplace mit wenigen Dateien an. Bei einem Plugin, das `setup` noch nie konfiguriert hat, ergänzt es nur `AGENTS.md`, `CLAUDE.md` und ein Icon. Nur in einem früher konfigurierten Repository hält es weiterhin die gemeinsamen Dateien im Sync. Du kannst es jederzeit erneut aufrufen.

## Ablauf

Welchen Weg `setup` nimmt, entscheidet der Ordner.

### Neues Repository

Der Ordner hat noch keine `plugin.json` und keine `marketplace.json`.

1. Sprache klären.
2. Git-Repository und GitHub-Adresse (`origin`) prüfen; fehlt etwas, nennt `setup` die Befehle und hört auf.
3. Fragen, ob es ein Plugin oder ein Marketplace wird, und die nötigen Angaben dazu.
4. Anlegen:
   - Plugin: `plugin.json`, `.claude-plugin/plugin.json`, ein erster Skill und `.gitignore`. Nennst du einen Marketplace, wird das Plugin dort eingetragen. Danach folgen die Schritte für ein bestehendes Plugin (Agent-Dateien, Icon, Lizenz).
   - Marketplace: `marketplace.json`, die Kataloge für Claude und Codex und `.gitignore`.

Committet wird nichts.

### Bestehendes Plugin

Der Ordner hat eine `plugin.json`, aber `setup` hat ihn noch nie konfiguriert.

1. Sprache klären, falls noch keine gespeichert ist.
2. Nennen, was fehlt, und nach deinem Ja schreiben:
   - `AGENTS.md`: gibt es sie nicht, wird sie mit wenigen Arbeitsregeln angelegt.
   - `CLAUDE.md`: gibt es sie nicht, wird sie angelegt; sie verweist nur auf `AGENTS.md`.
   - `assets/icon.png`: gibt es kein Icon, wird ein Platzhalter angelegt, den du durch dein eigenes ersetzt.
   - Ein Abschnitt des Plugin Managers in `AGENTS.md`, zwischen `<!-- plugin:plugin-manager -->` und `<!-- /plugin:plugin-manager -->`. Nur diesen Abschnitt hält `setup` aktuell.
3. Hat dein Plugin noch keine Lizenz, danach fragen („Welche Lizenz?“), bei MIT auch nach Jahr und Rechteinhaber. Geschrieben werden `LICENSE`, der Eintrag in `plugin.json` und `docs/license.md`. Mit „Später entscheiden“ wird nichts geschrieben.
4. Kurz melden, was geschrieben wurde oder dass nichts gefehlt hat.

Vorhandene Dateien werden nicht ersetzt. Git, `origin`, Marketplace und gemeinsame Dateien spielen hier keine Rolle.

### Früher konfiguriertes Repository

Der Ordner hat `.project/plugins/plugin-manager/`.

1. Sprache klären.
2. Git-Repository und `origin` prüfen.
3. Plugin oder Marketplace konfigurieren.
4. Gemeinsame Dateien anlegen und aktualisieren: erst nennt es die Dateien und schreibt nach deinem Ja; für geänderte Dateien entscheidest du je Datei. Danach listet es auf, was es geschrieben hat.
5. Eine Zeile „vollständig konfiguriert“.

Welche Dateien gemeinsam sind und was eine eigene Änderung bedeutet, steht unter [Gemeinsame Dateien](../files.md).

Eine Datei, die du behalten hast, holst du zurück, indem du `setup` darum bittest, zum Beispiel „Nimm das Makefile wieder in den Sync“.

Jedes Plugin gehört zu genau einem Marketplace. Willst du ihn wechseln oder liegt sein Ordner jetzt woanders, bitte `setup` darum.

In Plugins liegt auch ein Git-Hook, der die Standards vor jedem Commit prüft. Er läuft erst, wenn du ihn einmal pro Klon aktivierst: `git config core.hooksPath githooks`.

### Fragen aus dem Ablauf

`setup` fragt nur, was es nicht selbst wissen kann, und immer mit denselben Worten. Was die Fragen bedeuten:

#### Gilt für Beide

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Welche Bediensprache soll ich verwenden? Ich speichere sie in .project/operator.json und ergänze dafür .gitignore. | In welcher Sprache der Plugin Manager mit dir spricht | Nur für dich, wird nicht committet. Die Dokumentationssprachen sind davon unabhängig. |
| Meldung: Git-Repository oder GitHub-Adresse (`origin`) fehlt | Dein Ordner braucht beides | Führe die gezeigten Befehle aus und rufe `setup` erneut auf. Auf GitHub muss das Repository noch nicht existieren. |
| Plugin oder Marketplace? | Ein Plugin ist das Paket mit Skills, ein Marketplace das Verzeichnis, aus dem man installiert | Lege zuerst den Marketplace an, dann die Plugins. |

#### Marketplace

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Wie lautet der technische Name? | Die Kennung, zum Beispiel in `plugin@marketplace` | Kleinbuchstaben, Ziffern und Bindestriche. Mit `modify` änderbar, wer den Marketplace nutzt, fügt ihn danach neu hinzu. |
| Wie lautet der Anzeigename? | Der lesbare Name | Frei wählbar, mit `modify` änderbar. |
| Wer ist der Herausgeber? | Person oder Organisation, die den Marketplace veröffentlicht | Steht im Katalog und ist damit sichtbar. |

#### Plugin

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Wie lautet der technische Name? | Die Kennung, zum Beispiel in `/name:skill` | Kleinbuchstaben, Ziffern und Bindestriche. Das erste Skill-Gerüst heißt genauso; beim Bauen gibst du dem Skill seinen eigenen Namen. |
| Wie lautet der Anzeigename? | Der lesbare Name | Frei wählbar, mit `modify` änderbar. |
| Was tut das Plugin, in ein bis zwei Sätzen? | Die Beschreibung, die auch im Marketplace steht | „Noch offen“ ist erlaubt, mit `modify` änderbar. |
| Wer ist der Herausgeber? | Wer das Plugin veröffentlicht | Ist sichtbar. |
| Welche Dokumentationssprachen? | Deutsch, Englisch oder beide, mit einer Standardsprache | Jede Sprache heißt eigene Texte pflegen. |
| Welche Lizenz? | Was andere mit deinem Code dürfen | MIT erlaubt fast alles. Für eine andere Lizenz brauchst du ihren vollständigen Text. „Später entscheiden“ heißt: Es sind noch keine Rechte erteilt. |
| Welches Jahr steht im Copyright? (nur MIT) | Das Jahr im Copyright-Vermerk | |
| Wie soll der Skill heißen? | Der Name des ersten Skills | Kleinbuchstaben, Ziffern und Bindestriche; Aufruf als `/plugin:skill`. |
| Was tut der Skill, in einem Satz? | Seine Beschreibung | Was er dann wirklich tut, schreibst du in seine `SKILL.md`. |
| Wer ist Rechteinhaber? (nur MIT) | Wem die Rechte gehören | Das kann jemand anderes sein als der Herausgeber, zum Beispiel deine Firma. |
| In welchen Marketplace gehört das Plugin? | Der Marketplace-Ordner, in den das Plugin eingetragen wird | Er liegt geklont auf deinem Rechner und ist mit `setup` eingerichtet. Jedes Plugin gehört zu genau einem. |

#### Beim Schreiben und später

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Darf ich schreiben? | Darüber steht die Liste aller Dateien, die angelegt, geändert oder gelöscht werden. `../` meint ein anderes Repository, zum Beispiel deinen Marketplace. | Bei „Nein“ wird nichts davon geschrieben. |
| `<Datei>` weicht von der Vorlage ab. | Eine gemeinsame Datei und ihre Vorlage unterscheiden sich | „Meine Datei behalten“ lässt deine Fassung ohne Aktualisierung, bis du sie erneut änderst oder eine neue Vorlage kommt. |
| Stammt die plugin.json in diesem Ordner aus einem früheren Lauf dieses Setups, der vor dem Ende abgebrochen wurde? | Wird nur gefragt, wenn der Ordner schon eine plugin.json enthält | „Ja, den Lauf fortsetzen“ macht mit der Aufzeichnung der Konfiguration weiter; „Nein, abbrechen“ schreibt nichts. |
| Die Vorlage zu `<Datei>` ist entfallen. | Der Plugin Manager liefert diese Datei nicht mehr | Gefragt wirst du nur, wenn du sie geändert hattest. |

## Beispiel

`/plugin-manager:setup` (Codex: `$plugin-manager:setup`) in einem leeren, geklonten Repository oder in deinem bestehenden Plugin.

## Liest und schreibt

Bei einem bestehenden Plugin schreibt `setup` nur `AGENTS.md`, `CLAUDE.md` und `assets/icon.png`, wie oben beschrieben, dazu die Lizenz, wenn du eine wählst, und die Sprache, falls sie noch fehlt.

In einem neuen Repository schreibt es nur die oben genannten Dateien, im ausgewählten Marketplace dessen Eintrag, Kataloge und die Notiz, wo das Plugin auf deinem Rechner liegt.

In einem früher konfigurierten Repository liest es den Ordner, seine Git-Angaben und den ausgewählten Marketplace. Schreibt Verwaltungsdateien unter `.project/`, `.gitignore` (es ergänzt nur fehlende Regeln: `/.project/operator.json`, beim Anlegen auch die Zeilen der Ignore-Vorlage, bei einem Plugin einschließlich `/.project/plugins/*/local.json`), die gemeinsamen Dateien, den Schreibstil und beim Anlegen das Gerüst. Beim Anlegen eines Plugins und beim Wechsel des Marketplace ändert es auch den ausgewählten Marketplace-Ordner, beim Wechsel zusätzlich den bisherigen. Gelöscht werden nur gemeinsame Dateien, deren Vorlage entfallen ist: unveränderte von selbst, geänderte nur nach deiner Entscheidung.

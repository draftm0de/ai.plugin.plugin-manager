# 🛠 :skill

**Deutsch** | [English](../../en/skills/skill.md)

[Start](../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md) · [Entwicklung](../development.md) · [Gemeinsame Dateien](../files.md)

## Beschreibung

Mit `skill` legst du in deinem Plugin einen neuen Skill an oder änderst die Beschreibung eines bestehenden. Ein neuer Skill bekommt seine Dateien mit dem festen Aufbau; was er tun soll, schreibst du danach selbst oder beschreibst es dem Assistenten.

## Ablauf

1. Prüft, ob der Ordner ein Plugin-Repository ist.
2. Rufst du `skill` ohne Auftrag auf, fragt es, woran es arbeiten soll, und zeigt die vorhandenen Skills. Mit Auftrag legt es gleich los und fragt nur nach, was fehlt.
3. Neuer Skill: legt `skills/<name>/SKILL.md`, `skills/<name>/requires.json` und `commands/<name>.md` an und nennt die Dateien. Fehlt einem vorhandenen Skill die Datei unter `commands/`, wird sie ergänzt.
4. Beschreibung ändern: zeigt die bisherige, schlägt die neue vor und schreibt erst nach deinem Ja.

### Fragen aus dem Ablauf

| Frage | Was ist das? | Worauf achten |
| --- | --- | --- |
| Woran soll ich arbeiten? | Neuen Skill anlegen oder eine Beschreibung ändern | Kommt nur, wenn du keinen Auftrag mitgibst. |
| Wie soll der Skill heißen? | Der Name im Aufruf `/<plugin>:<name>` | Kleinbuchstaben, Ziffern und einzelne Bindestriche. |
| Was tut der Skill, in einem Satz? | Die Beschreibung des neuen Skills | Daran erkennt der Assistent, wofür der Skill da ist. |
| Welchen Skill soll ich ändern? | Der Skill, dessen Beschreibung sich ändert | Die vorhandenen Skills stehen zur Wahl. |
| Darf ich schreiben? | Darüber stehen die neue Beschreibung und die Dateien, die sich ändern | Bei „Nein“ bleibt alles, wie es ist. |

## Beispiel

„Lege einen Skill `count-words` an, der die Wörter eines Textes zählt.“

## Liest und schreibt

Liest `plugin.json` sowie Name und Beschreibung deiner Skills. Schreibt nur die genannten Dateien in deinem Plugin, nie im installierten Plugin Manager. Nichts wird eingecheckt oder veröffentlicht.

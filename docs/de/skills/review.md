# 🛠 :review

**Deutsch** | [English](../../en/skills/review.md)

[Start](../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md) · [Entwicklung](../development.md) · [Gemeinsame Dateien](../files.md)

## Beschreibung

`review` sucht Widersprüche zwischen `SCOPE.md`, Quellcode, Skill-Texten und Dokumentation und führt dich durch die Auflösung. Zuerst bekommst du den Bericht, dabei ändert sich nichts. Danach behebt es die eindeutigen Befunde nach deinem Ja und fragt dich einzeln, wo es unsicher ist. Es führt keinen Code deines Repositorys aus und committet nichts.

## Ablauf

1. Prüft Struktur und Belege und meldet eine noch offene Einrichtung.
2. Vergleicht Anforderungen, Code, Skill-Texte und Dokumentation und versucht jeden Befund zu widerlegen.
3. Berichtet jeden Befund mit Stelle, Vorschlag und Aufwand.
4. Behebt die eindeutigen Befunde nach einem Ja für die ganze Liste.
5. Fragt dich zu jedem offenen Befund einzeln.
6. Vergleicht die geänderten Stellen erneut und sagt, was offen bleibt.

### Fragen aus dem Ablauf

| Frage | Was ist das? | Beachte |
| --- | --- | --- |
| Soll ich /plugin-manager:setup (in Codex: $plugin-manager:setup) jetzt ausführen? | Die Einrichtung fehlt oder ist unvollständig | Den Bericht bekommst du, geändert wird erst danach. |
| Soll ich mit der Auflösung beginnen? | Der Bericht ist fertig | Das Ja ändert nichts, es beginnt nur die Auflösung. |
| Soll ich diese eindeutigen Änderungen vornehmen? | Die Liste mit den betroffenen Dateien | Ein Ja gilt nur für diese Liste. |
| Was soll gelten? | Ein offener Befund mit Auswahl und Empfehlung; je Befund formuliert, nicht fest | Ohne Antwort bleibt er offen. |
| Sollen die Tests laufen? | Nach Änderungen am Code | Ohne Lauf gilt geänderter Code als ungetestet. |

## Beispiel

`/plugin-manager:review` (Codex: `$plugin-manager:review`) bevor du eine neue Version veröffentlichst.

## Liest und schreibt

Liest die öffentlichen Dateien des Repositorys. Schreibt nur, was du bestätigt oder beantwortet hast, nie verwaltete Dateien. Committet, pusht und veröffentlicht nichts.

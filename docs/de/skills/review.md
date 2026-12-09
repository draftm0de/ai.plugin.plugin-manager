# 🛠 :review

**Deutsch** | [English](../../en/skills/review.md)

[Start](../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md) · [Entwicklung](../development.md) · [Gemeinsame Dateien](../files.md)

## Beschreibung

`review` sucht Widersprüche zwischen `SCOPE.md`, Quellcode, Skill-Texten und Dokumentation und führt dich durch die Auflösung. Zuerst bekommst du den Bericht. Von allein gespeichert wird nur dieser Bericht, im ignorierten Ordner `.project/review/`; sonst ändert sich bis zu deinem Ja nichts. Danach behebt es die eindeutigen Befunde nach deinem Ja und fragt dich einzeln, wo es unsicher ist. Es führt keinen Code deines Repositorys aus und committet nichts.

## Ablauf

1. Prüft Struktur und Belege und meldet eine noch offene Einrichtung. Wenn du nicht in Worten alles verlangst („prüfe alles“), vergleicht es nur, was sich seit dem letzten gespeicherten Bericht geändert hat; ohne brauchbaren Bericht prüft es das ganze Repository und sagt, welches von beiden gilt.
2. Vergleicht Anforderungen, Code, Skill-Texte und Dokumentation in Teilen.
3. Prüft jeden Befund erneut unabhängig, allein anhand der zitierten Stellen und der Anforderung. Widerlegte Befunde erscheinen nur als Zahl.
4. Berichtet die bestätigten und unklaren Befunde mit Stelle, Vorschlag und Aufwand und speichert den Bericht im ignorierten Ordner `.project/review/`.
5. Behebt die eindeutigen Befunde nach einem Ja für die ganze Liste.
6. Fragt dich am Ende zu jedem offenen Befund einzeln.
7. Vergleicht die geänderten Stellen erneut und sagt, was offen bleibt.

### Fragen aus dem Ablauf

| Frage | Was ist das? | Beachte |
| --- | --- | --- |
| Soll ich /plugin-manager:setup (in Codex: $plugin-manager:setup) jetzt ausführen? | Die Einrichtung fehlt oder ist unvollständig | Den Bericht bekommst du, geändert wird erst danach. |
| Soll je ein Hilfsagent pro Gruppe die Befunde unabhängig prüfen? | Beginn des Laufs | Jeder Agent verursacht zusätzliche Kosten. Ohne Ja werden die Befunde nacheinander geprüft, ebenso unabhängig. |
| Soll ich mit der Auflösung beginnen? | Der Bericht ist fertig | Das Ja ändert nichts, es beginnt nur die Auflösung. |
| Soll ich diese eindeutigen Änderungen vornehmen? | Die Liste mit den betroffenen Dateien | Ein Ja gilt nur für diese Liste. |
| Was soll gelten? | Ein offener Befund mit Auswahl und Empfehlung; je Befund formuliert, nicht fest | Ohne Antwort bleibt er offen. |
| Sollen die Tests laufen? | Nach Änderungen am Code | Ohne Lauf gilt geänderter Code als ungetestet. |

## Beispiel

`/plugin-manager:review` (Codex: `$plugin-manager:review`) bevor du eine neue Version veröffentlichst.

## Liest und schreibt

Liest die öffentlichen Dateien des Repositorys. Schreibt den Bericht ohne Rückfrage in den ignorierten Ordner `.project/review/` und sonst nur, was du bestätigt oder beantwortet hast; verwaltete Dateien nur auf deine ausdrückliche Entwicklungsanweisung. Committet, pusht und veröffentlicht nichts.

# 🛠 :verify

**Deutsch** | [English](../../en/skills/verify.md)

[Start](../../../README.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Begriffe](../concepts.md) · [Entwicklung](../development.md) · [Gemeinsame Dateien](../files.md)

## Beschreibung

`verify` sagt dir, ob dein Repository den Regeln entspricht. Es erkennt selbst, ob es ein Plugin oder ein Marketplace ist, und prüft Aufbau und Dokumentation. Eine Einrichtung mit `setup` ist nicht nötig. Es liest nur: Es ändert nichts und führt keinen Code deines Repositorys aus.

## Ablauf

1. Erkennt selbst, ob Plugin oder Marketplace.
2. Prüft die Struktur, die Dokumentation und, wo ein Plugin Dateien im Sync hält, die Hash-Dateien.

### Was im Bericht steht

| Begriff | Was heißt das? |
| --- | --- |
| Struktur gültig | Manifeste, Kataloge, Skills und Ordner passen zu den Regeln. Es sagt nichts darüber, ob dein Skill das Richtige tut. |
| Lokale Zuordnung unvollständig | Auf diesem Rechner fehlt der Pfad zum Marketplace oder zu den Plugins. Nach einem frischen Klon ist das normal; zum lokalen Installieren braucht es ihn. |
| Warnungen zur Doku | Fehlende Seiten, Überschriften oder Links. Sie lassen nichts scheitern. |
| Nicht geprüft | Ob Claude oder Codex das Plugin laden und wie sich der Skill dort verhält. |

## Beispiel

`/plugin-manager:verify` (Codex: `$plugin-manager:verify`) vor dem Pushen.

## Liest und schreibt

Liest das Repository. Schreibt nichts und führt keinen Code des Repositorys aus. Die CI eines mit `setup` eingerichteten Repositorys prüft zusätzlich die gemeinsamen Standards.

# 🛠 Skills

**Deutsch** | [English](../en/skills.md)

[Start](../../README.md) · [Installation](installation.md) · [Skills](skills.md) · [Begriffe](concepts.md) · [Entwicklung](development.md) · [Gemeinsame Dateien](files.md)

Ein Skill ist vergleichbar mit einer Arbeitsanleitung für einen Mitarbeiter.

Er beschreibt, wie der KI-Assistent eine bestimmte Aufgabe erledigen soll, welche Regeln dabei gelten und welche Schritte einzuhalten sind.

Plugin Manager bringt die folgenden Skills mit, je einen pro Aufgabe. In Claude Code rufst du sie mit `/` und ihrem Namen auf, in Codex mit `$`; beide Formen stehen bei jedem Skill. In ChatGPT beschreibst du die Aufgabe oder wählst den Skill aus.

## 📖 Skills

### docs

`/plugin-manager:docs` · Codex: `$plugin-manager:docs`

`docs` kümmert sich um den Aufbau deiner Dokumentation. Einen Teil der Seiten erstellt es selbst, bei den anderen schreibst du die Texte und es kommt nur auf die Struktur an. Fehlende Seiten legt es an. Was nicht passt, bekommst du gemeldet.

Welche Seiten das sind und was geprüft wird, hängt davon ab, ob dein Repository ein Plugin oder ein Marketplace ist. `docs` erkennt das selbst.

📖 [/plugin-manager:docs – Mehr dazu](skills/docs.md)

### modify

`/plugin-manager:modify` · Codex: `$plugin-manager:modify`

Mit `modify` änderst du, was dein Repository über sich sagt: den technischen Namen, den Anzeigenamen und die Beschreibung. Ein Marketplace hat keine Beschreibung. Zuerst siehst du, welche Dateien sich ändern würden, auch im Eintrag des Marketplace. Geschrieben wird erst nach deinem Ja. Name und Adresse des Repositorys bleiben, die Dokumentation schreibt `modify` nicht um.

📖 [/plugin-manager:modify – Mehr dazu](skills/modify.md)

### review

`/plugin-manager:review` · Codex: `$plugin-manager:review`

`review` sucht Widersprüche zwischen `SCOPE.md`, Quellcode, Skill-Texten und Dokumentation und führt dich durch die Auflösung. Zuerst bekommst du den Bericht. Von allein gespeichert wird nur dieser Bericht, im ignorierten Ordner `.project/review/`; sonst ändert sich bis zu deinem Ja nichts. Danach behebt es die eindeutigen Befunde nach deinem Ja und fragt dich einzeln, wo es unsicher ist. Es führt keinen Code deines Repositorys aus und committet nichts.

📖 [/plugin-manager:review – Mehr dazu](skills/review.md)

### setup

`/plugin-manager:setup` · Codex: `$plugin-manager:setup`

Hier beginnst du. `setup` konfiguriert dein geklontes Repository als Plugin oder als Marketplace und fragt dich dafür Schritt für Schritt, was es wissen muss. Das Repository braucht eine GitHub-Adresse (`origin`); fehlt sie, nennt `setup` die Befehle und hört auf. Danach hält es die gemeinsamen Dateien im Sync. Bevor es schreibt, nennt es die Dateien. Hast du eine davon selbst geändert, entscheidest du, ob deine Fassung bleibt oder die Vorlage übernommen wird. Du kannst es jederzeit erneut aufrufen.

📖 [/plugin-manager:setup – Mehr dazu](skills/setup.md)

### verify

`/plugin-manager:verify` · Codex: `$plugin-manager:verify`

`verify` sagt dir, ob dein Repository den Regeln entspricht. Es erkennt selbst, ob es ein Plugin oder ein Marketplace ist, und prüft Aufbau, gemeinsame Standards und Dokumentation. Inhaltliche Widersprüche sucht `review`. Es liest nur: Es ändert nichts und führt keinen Code deines Repositorys aus.

📖 [/plugin-manager:verify – Mehr dazu](skills/verify.md)

<hr>

Diese Seite wird automatisch über `/plugin-manager:docs` (in Codex: `$plugin-manager:docs`) erstellt. Ändere sie nicht von Hand.

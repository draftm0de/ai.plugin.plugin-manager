# Plugin Manager

**Deutsch** | [English](README.en.md)

<img src="assets/icon.png" alt="draftmode.io" width="48">

[Start](README.md) · [Installation](.plugins/plugin-manager/docs/de/installation.md) · [Skills](.plugins/plugin-manager/docs/de/skills.md) · [Begriffe](.plugins/plugin-manager/docs/de/concepts.md)

Der Plugin Manager ist ein Plugin, mit dem du standardisiert

- **Plugins** und
- **Marketplaces**

erstellst, entwickelst und wartest.

Eigene Skills (`:setup`, `:docs`, `:modify`, `:skill`, `:verify`) führen dich durch die einzelnen Schritte.

## ⚡ Schnellstart

### Installation

Du fügst den Marketplace einmal hinzu und installierst daraus den Plugin Manager.

#### Claude

- [Claude CLI](.plugins/plugin-manager/docs/de/installation.md#claude-cli)
- [Claude Desktop App](.plugins/plugin-manager/docs/de/installation.md#claude-desktop-app)

#### ChatGPT

- [Codex CLI](.plugins/plugin-manager/docs/de/installation.md#codex-cli)
- [ChatGPT Desktop App](.plugins/plugin-manager/docs/de/installation.md#chatgpt-desktop-app)

### Einrichtung

`/plugin-manager:setup`

In einem leeren, geklonten Repository mit GitHub-Adresse (`origin`) legt `setup` ein neues Plugin oder einen Marketplace an. In einem bestehenden Plugin oder Marketplace ergänzt es nur, was fehlt.

In Claude Code rufst du die Skills wie oben auf. In Codex schreibst du `$` statt `/`, zum Beispiel `$plugin-manager:setup`. In ChatGPT beschreibst du die Aufgabe oder wählst den Skill aus.

### Ein Plugin bauen

Zum Entwickeln brauchst du keinen eigenen Skill-Aufruf. Nach der Einrichtung öffnest du den Ordner deines Plugins und beschreibst einfach, was du haben möchtest, zum Beispiel:

```text
Ich möchte ein Plugin, das aus meinen Meeting-Notizen eine Aufgabenliste erstellt.
Jede Aufgabe soll eine verantwortliche Person und, wenn genannt, einen Termin haben.
Frag mich zuerst, was unklar ist.
```

### Python-Skripte im eigenen Plugin starten

In diesem Checkout kannst du mit Python ab 3.10 ein Skript über das eingebettete Paket starten.
Speichere zum Beispiel diese Zeilen als `beispiel.py` im Plugin-Ordner.

```python
from plugin_manager import Context


def main(ctx: Context):
    print(ctx.plugin_name, ctx.language)


main(context)
```

```sh
python3 -B skills/_plugins/plugin-manager/run.py --language de script beispiel.py
```

Der Starter stellt `context` bereit. [BUNDLE.md](BUNDLE.md) beschreibt den Aufruf aus anderen
Ordnern, die Pfade und die Übergabe aus Python. Die Einrichtung verteilt diesen Starter noch nicht.

## 🛠 Features

### :setup

Legt in einem leeren Repository ein neues Plugin oder einen Marketplace an. Ein bestehendes Plugin bekommt nur AGENTS.md, CLAUDE.md, ein Icon und auf Wunsch eine Lizenz.

📖 [/plugin-manager:setup – Mehr dazu](.plugins/plugin-manager/docs/de/skills/setup.md)

### :docs

Prüft die Struktur der Dokumentation, schreibt die erzeugten Seiten neu und legt fehlende Seiten `skills/<skill>.md` an. Du bekommst einen Bericht, was wo fehlt und was jeder Bereich enthalten soll.

📖 [/plugin-manager:docs – Mehr dazu](.plugins/plugin-manager/docs/de/skills/docs.md)

### :modify

Ändert Name, Anzeigename und Beschreibung. Zeigt zuerst, was sich ändert, und schreibt erst nach deinem Ja.

📖 [/plugin-manager:modify – Mehr dazu](.plugins/plugin-manager/docs/de/skills/modify.md)

### :skill

Legt in deinem Plugin einen neuen Skill an oder ändert die Beschreibung eines bestehenden. Was der Skill tun soll, schreibt es nicht.

📖 [/plugin-manager:skill – Mehr dazu](.plugins/plugin-manager/docs/de/skills/skill.md)

### :verify

Prüft nur lesend, ob Aufbau und Dokumentation den Regeln entsprechen.

📖 [/plugin-manager:verify – Mehr dazu](.plugins/plugin-manager/docs/de/skills/verify.md)

# Tests

## Struktur

```text
tests/
  unit/<bereich>/         eine abgegrenzte Funktion oder Regel, nicht Benötigtes ist ersetzt
  integration/<bereich>/  mehrere Teile über echte Schnittstellen (Dateien, Git, Skriptaufruf), ohne Modell
  contracts/              prüft die ausgelieferten Dateien selbst (Manifeste, Meldungstexte, Skilltexte)
  native/                 ein echtes externes Werkzeug; nur bei Bedarf anlegen
  behavior/<bereich>/     ein echtes Modell nimmt teil; läuft nur auf ausdrücklichen Wunsch
  fixtures/               keine Tests, nur erfundene Testdaten
  support/                keine Tests, nur gemeinsame Helfer
```

Jeder Ordner mit Tests hat eine `__init__.py`; sonst überspringt unittest ihn still.

`behavior/` ist nach Bereich gegliedert. Gemeinsame Runner, die mehreren Bereichen dienen, liegen direkt in
`behavior/`. Heute gibt es nur solche Runner.

## Bereich

`<bereich>` ist das, dessen Verhalten der Test prüft:

- ein Skill, benannt wie sein Ordner unter `skills/`, oder
- eine gemeinsame Komponente, benannt wie ihr Modul oder Ordner.

| Bereich | Was dazugehört |
| --- | --- |
| `setup` | Skill setup: neues Plugin oder neuer Marketplace, Lizenz für ein vorhandenes Plugin |
| `docs` | Skill docs: Dokumentation anlegen, erzeugte Seiten schreiben, Antwort des Laufs (`documentation.py`) |
| `modify` | Skill modify: Angaben eines Plugins oder Marketplace ändern |
| `skill` | Skill skill: Skill hinzufügen oder seine Beschreibung ändern |
| `verify` | Skill verify und seine Prüfskripte unter `skills/_shared/scripts/verify/` |
| `ensure` | `ensure.py`: Vorlagen in ein Repository bringen, auch aus einem fremden Plugin heraus |
| `messages` | Meldungen: Aufbau, Wortlaut, Sprache und Befehlsrahmen (Modul `messages`, `base.py`) |
| `operator_language` | `operator_language.py`: Bediensprache lesen und speichern |
| `runtime_context` | `runtime_context.py`: Kontext aus dem Ort der Einstiegsdatei auflösen |
| `plugin` | `verify/metadata.py`: Host-Metadaten eines Plugin-Repositorys erzeugen |
| `make` | `make.mk` und seine Tools in einem Plugin- oder Marketplace-Repository, ohne Plugin Manager |
| `marketplace` | Werkzeuge eines Marketplace unter `skills/_shared/scripts/marketplace/`: Kataloge, Pakete, lokale Installation |
| `run_tests` | `scripts/run_tests.py`: Auswahl und Ausführung der Testschichten |
| `model_call` | `tests/behavior/model_call.py`: die eine Stelle, die ein Modell startet (hier ohne Modell geprüft) |
| `run_cases` | `tests/behavior/run_cases.py`: Modellfälle bewerten und auflisten (ohne Modell) |
| `run_skills` | `tests/behavior/run_skills.py`: Skillfälle und ihre Bewertung (ohne Modell) |

Regeln:

- Namen mit Unterstrich statt Bindestrich.
- Derselbe Bereich heißt unter `unit/` und `integration/` gleich.
- Prüft ein Test mehrere Bereiche, zählt der, dessen Verhalten das erwartete Ergebnis bestimmt.
- Keine Sammelordner wie `misc` oder `common`, keine Ordner nach Anlass wie `regression` oder `update`.
- `contracts/` braucht keinen Bereichsordner; nur anlegen, wenn mehrere Dateien zusammengehören.

## Einordnung

Die erste passende Regel gilt:

1. Ein echtes Modell nimmt teil: `behavior/<bereich>/`.
2. Der Test braucht ein echtes externes Werkzeug: `native/`.
3. Prüfgegenstand sind die ausgelieferten Dateien selbst: `contracts/`.
4. Verhalten einer abgegrenzten Funktion oder Regel: `unit/<bereich>/`.
5. Zusammenspiel über echte Schnittstellen: `integration/<bereich>/`.

Dass ein Test einen Prozess startet oder temporäre Ordner nutzt, entscheidet allein noch nichts. Prüft ein Test
das Verhalten eines Skripts mit vorbereiteten Eingaben, gehört er nach `unit` oder `integration`, auch wenn die
Anforderung für das ganze Repository gilt.

## Ausführen

`make test` führt `unit`, `integration` und `contracts` aus, nie `native` oder `behavior`. Eine einzelne leere
Schicht wird als `NOT RUN` gemeldet; findet ein Aufruf gar keinen Test, endet er mit Fehler.

```bash
make test
```

Ein Bereich allein:

```bash
make test TEST_GROUP=docs
```

Die gefundenen Tests auflisten, ohne sie auszuführen:

```bash
python3 -B scripts/run_tests.py --list
```

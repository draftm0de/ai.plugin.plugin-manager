"""R53: docs answers with one finished message from the helper."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.support.delivery import documentation


class DocsResult(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "plugin.json").write_text(json.dumps({"name": "fictional"}))

    def message(self, created=(), updated=(), warnings=(), facts=()):
        return documentation.result_message(
            self.root, list(created), list(updated), list(warnings), list(facts), "de"
        )

    def test_with_nothing_to_report_only_the_status_line(self):
        self.assertEqual("Plugin fictional Doku: vollständig", self.message())

    def test_changes_and_open_points_are_listed_before_the_status(self):
        text = self.message(
            created=[".plugins/plugin-manager/docs/de/skills/x.md"],
            updated=[".plugins/plugin-manager/docs/de/skills.md"],
            warnings=[
                ".plugins/plugin-manager/docs/de/skills/x.md: „Ablauf“ ist noch zu schreiben: die Schritte",
                ".plugins/plugin-manager/docs/de/skills/x.md: „Beispiel“ ist noch zu schreiben: eines",
            ],
        )
        self.assertEqual(
            "Neu geschrieben:\n- .plugins/plugin-manager/docs/de/skills.md\n\nNeu angelegt:\n- .plugins/plugin-manager/docs/de/skills/x.md\n\n"
            'Noch zu schreiben:\n- .plugins/plugin-manager/docs/de/skills/x.md: "Ablauf" (die Schritte); "Beispiel" (eines)\n\nPlugin fictional Doku: 2 Warnungen',
            text,
        )

    def test_the_blocks_follow_the_fixed_order_and_missing_facts_come_before_the_other_warnings(
        self,
    ):  # R53
        text = self.message(
            created=[".plugins/plugin-manager/docs/de/skills/x.md"],
            updated=[".plugins/plugin-manager/docs/de/skills.md"],
            warnings=[
                "README.md: kaputt",
                ".plugins/plugin-manager/docs/de/skills/x.md: „Ablauf“ ist noch zu schreiben: die Schritte",
            ],
            facts=["url"],
        )
        self.assertEqual(
            "Neu geschrieben:\n- .plugins/plugin-manager/docs/de/skills.md\n\nNeu angelegt:\n- .plugins/plugin-manager/docs/de/skills/x.md\n\n"
            'Noch zu schreiben:\n- .plugins/plugin-manager/docs/de/skills/x.md: "Ablauf" (die Schritte)\n\nFehlende Angaben:\n- Adresse des Marketplace\n\n'
            "Warnungen:\n- README.md: kaputt\n\nPlugin fictional Doku: 3 Warnungen",
            text,
        )

    def test_every_warning_is_shown_and_counted(self):
        placeholder = (
            ".plugins/plugin-manager/docs/de/skills.md: nicht ersetzte Platzhalter der Vorlage"
        )
        text = self.message(
            warnings=["README.md: kaputt", placeholder]
        )  # no open skill page explains it
        self.assertEqual(
            "Warnungen:\n- README.md: kaputt\n- .plugins/plugin-manager/docs/de/skills.md: nicht ersetzte Platzhalter der Vorlage\n\nPlugin fictional Doku: 2 Warnungen",
            text,
        )
        text = self.message(
            warnings=[
                ".plugins/plugin-manager/docs/de/skills/x.md: „Beschreibung“ ist noch zu schreiben: Schritte",
                placeholder,
            ]
        )
        self.assertNotIn("Platzhalter", text)
        self.assertIn("1 Warnung", text)

    def test_the_placeholder_of_skills_md_goes_only_with_an_open_description(
        self,
    ):  # R53
        placeholder = (
            ".plugins/plugin-manager/docs/de/skills.md: nicht ersetzte Platzhalter der Vorlage"
        )
        text = self.message(
            warnings=[
                ".plugins/plugin-manager/docs/de/skills/x.md: „Beschreibung“ ist noch zu schreiben: was x tut",
                placeholder,
            ]
        )
        self.assertNotIn("Platzhalter", text)  # the open description explains it
        text = self.message(
            warnings=[
                ".plugins/plugin-manager/docs/de/skills/x.md: „Ablauf“ ist noch zu schreiben: die Schritte",
                placeholder,
            ]
        )
        self.assertIn(
            ".plugins/plugin-manager/docs/de/skills.md: nicht ersetzte Platzhalter der Vorlage",
            text,
        )  # another open section does not
        self.assertIn("2 Warnungen", text)

    def test_an_emptied_description_is_listed_beside_an_open_one(self):  # R53
        warnings = [
            ".plugins/plugin-manager/docs/de/skills/x.md: „Beschreibung“ ist noch zu schreiben: was x tut",
            ".plugins/plugin-manager/docs/de/skills/y.md: „Beschreibung“ ist noch zu schreiben: was y tut",
            ".plugins/plugin-manager/docs/de/skills.md: nicht ersetzte Platzhalter der Vorlage",
        ]
        text = self.message(warnings=warnings)
        self.assertIn(
            '.plugins/plugin-manager/docs/de/skills/x.md: "Beschreibung" (was x tut)',
            text,
        )
        self.assertIn(
            '.plugins/plugin-manager/docs/de/skills/y.md: "Beschreibung" (was y tut)',
            text,
        )

    def test_the_saved_operator_language_is_used(self):
        self.assertEqual("en", documentation.operator_language(self.root))
        (self.root / ".plugins").mkdir()
        (self.root / ".plugins/operator.json").write_text(json.dumps({"language": "de"}))
        self.assertEqual("de", documentation.operator_language(self.root))


if __name__ == "__main__":
    unittest.main()

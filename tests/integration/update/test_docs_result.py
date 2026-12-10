"""R53: docs answers with one finished message from the helper."""

import ast
import json
import re
import tempfile
import unittest
from pathlib import Path

from tests.support.delivery import documentation

ROOT = Path(__file__).resolve().parents[3]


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

    def test_the_placeholder_of_skills_md_goes_only_with_an_open_description(self):  # R53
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
            '.plugins/plugin-manager/docs/de/skills/x.md: "Beschreibung" (was x tut)', text
        )
        self.assertIn(
            '.plugins/plugin-manager/docs/de/skills/y.md: "Beschreibung" (was y tut)', text
        )

    def test_every_finding_text_the_check_asks_for_is_worded_in_both_languages_with_the_same_placeholders(
        self,
    ):
        tree = ast.parse(
            (ROOT / "skills/_shared/scripts/verify/docs.py").read_text(encoding="utf-8")
        )
        codes = {
            node.args[2].value
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "say"
            and len(node.args) > 2
            and isinstance(node.args[2], ast.Constant)
        }
        codes |= {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.startswith("docs_")
        }
        self.assertIn("docs_icon_missing", codes)
        self.assertGreater(len(codes), 30)
        english, german = (
            json.loads(
                (ROOT / f"skills/_shared/messages/plugin/{language}.json").read_text(
                    encoding="utf-8"
                )
            )["findings"]
            for language in ("en", "de")
        )
        for code in sorted(codes):
            with self.subTest(code=code):
                self.assertIn(code, english)
                self.assertIn(code, german)
                self.assertNotEqual(english[code], german[code])
                self.assertEqual(
                    sorted(re.findall(r"\{\w+\}", english[code])),
                    sorted(re.findall(r"\{\w+\}", german[code])),
                )
        self.assertEqual(
            "README.md: Linkziel fehlt: x.md",
            german["docs_link_missing"].format(name="README.md", link="x.md"),
        )

    def test_the_saved_operator_language_is_used(self):
        self.assertEqual("en", documentation.operator_language(self.root))
        (self.root / ".plugins").mkdir()
        (self.root / ".plugins/operator.json").write_text(json.dumps({"language": "de"}))
        self.assertEqual("de", documentation.operator_language(self.root))


if __name__ == "__main__":
    unittest.main()

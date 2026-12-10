"""R53: every finding of the documentation check is worded in the shipped texts."""

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class DocsFindingTexts(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

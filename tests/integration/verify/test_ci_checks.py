"""R37, R47: the scripts a repository runs in CI check the documentation structure and the sync hash files."""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from messages import base as messages
from verify import docs

R = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())

TEXTS = messages.Texts.of(R / "skills")


class DocumentationCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_without_selected_languages_nothing_is_checked_and_the_result_says_so(self):
        result = docs.check(self.root, texts=TEXTS)
        self.assertEqual(
            (True, "not_created"), (result["valid"], result["documentation"])
        )

    def test_with_selected_languages_missing_pages_are_findings(self):
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        result = docs.check(self.root, texts=TEXTS)
        self.assertTrue(result["valid"])  # findings are warnings, never a failure
        self.assertIn(
            ".plugins/plugin-manager/docs/en/concepts.md: missing page",
            result["warnings"],
        )
        for actions, annotated in (
            ("true", True),
            ("", False),
        ):  # captured: a test must not annotate the real CI run
            output = io.StringIO()
            with (
                patch.dict(os.environ, {"GITHUB_ACTIONS": actions}),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(0, docs.main(["--source", str(self.root)]))
            self.assertEqual(
                annotated,
                "::warning::.plugins/plugin-manager/docs/en/concepts.md: missing page"
                in output.getvalue(),
            )
        self.assertIn(
            '"Example" is still to be written: one fictional example',
            " ".join(
                docs.open_sections(
                    ".plugins/plugin-manager/docs/en/skills/x.md",
                    "## Example\n\n{{SKILL_1_3}}\n",
                    "en",
                    "plugin",
                    TEXTS,
                    "en",
                )
            ),
        )

    def test_a_settings_file_that_cannot_be_parsed_is_reported_with_its_code_never_as_its_raw_text(
        self,
    ):  # R26, R37
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text(
            "{ not json"
        )
        warnings = " ".join(docs.check(self.root, texts=TEXTS)["warnings"])
        self.assertIn("has a content this version does not read", warnings)
        self.assertNotIn("Expecting", warnings)
        self.assertNotIn("line 1 column", warnings)

    def test_an_unexpected_error_is_no_warning(self):  # R26
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text("{}")
        for error in (ValueError("fictional"), OSError("fictional")):
            with (
                self.subTest(error=error),
                patch.object(docs, "validate", side_effect=error),
                self.assertRaises(type(error)),
            ):
                docs.check(self.root, texts=TEXTS)

    def test_a_failure_of_the_settings_is_worded_in_the_message_language_of_the_call(
        self,
    ):  # R26, R37
        shutil.copytree(
            R / "skills/_shared/messages", self.root / "skills/_shared/messages"
        )  # the texts of the checked repository
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["fr"], "default_language": "fr"},
                }
            )
        )
        english, german = (
            docs.check(self.root, language, texts=TEXTS)["warnings"]
            for language in ("en", "de")
        )
        self.assertIn(
            "could not be completed, because the documentation languages are not valid",
            " ".join(english),
        )
        self.assertIn("konnte nicht abgeschlossen werden, weil", " ".join(german))
        self.assertEqual(
            english, docs.check(self.root, texts=TEXTS)["warnings"]
        )  # English without a language
        for language, marker in (
            ("de", "konnte nicht abgeschlossen werden"),
            ("en", "could not be completed"),
            (None, "could not be completed"),
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(
                    0,
                    docs.main(
                        ["--source", str(self.root)]
                        + (["--message-language", language] if language else [])
                    ),
                )
            self.assertIn(marker, output.getvalue())


if __name__ == "__main__":
    unittest.main()

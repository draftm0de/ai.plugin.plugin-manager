"""R37, R47: the scripts a repository runs in CI check the documentation structure and the sync hash files."""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import messages_base
from verify import docs, hashes

R = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())

TEXTS = messages_base.Texts(R / "skills/_shared/messages")


class DocumentationCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_without_selected_languages_nothing_is_checked_and_the_result_says_so(self):
        result = docs.check(self.root, texts=TEXTS)
        self.assertEqual((True, "not_created"), (result["valid"], result["documentation"]))

    def test_with_selected_languages_missing_pages_are_findings(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        result = docs.check(self.root, texts=TEXTS)
        self.assertTrue(result["valid"])  # findings are warnings, never a failure
        self.assertIn("docs/en/development.md: missing page", result["warnings"])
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
                annotated, "::warning::docs/en/development.md: missing page" in output.getvalue()
            )
        self.assertIn(
            '"Example" is still to be written: one fictional example',
            " ".join(
                docs.open_sections(
                    "docs/en/skills/x.md",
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
        (self.root / "docs").mkdir()
        (self.root / "docs/documentation.json").write_text("{ not json")
        warnings = " ".join(docs.check(self.root, texts=TEXTS)["warnings"])
        self.assertIn("has a content this version does not read", warnings)
        self.assertNotIn("Expecting", warnings)
        self.assertNotIn("line 1 column", warnings)

    def test_an_unexpected_error_is_no_warning(self):  # R26
        (self.root / "docs").mkdir()
        (self.root / "docs/documentation.json").write_text("{}")
        for error in (ValueError("fictional"), OSError("fictional")):
            with self.subTest(error=error), patch.object(docs, "validate", side_effect=error):
                with self.assertRaises(type(error)):
                    docs.check(self.root, texts=TEXTS)

    def test_a_failure_of_the_settings_is_worded_in_the_message_language_of_the_call(
        self,
    ):  # R26, R37
        shutil.copytree(
            R / "skills/_shared/messages", self.root / "skills/_shared/messages"
        )  # the texts of the checked repository
        (self.root / "docs").mkdir()
        (self.root / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["fr"], "default_language": "fr"},
                }
            )
        )
        english, german = (
            docs.check(self.root, language, texts=TEXTS)["warnings"] for language in ("en", "de")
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

    def test_the_copy_in_a_repository_runs_without_the_manager_and_writes_nothing(self):
        shutil.copytree(
            R / "scripts/verify",
            self.root / "scripts/verify",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        for relative in (
            "skills/_shared/scripts/messages_base.py",
            "skills/_shared/messages/base/de.json",
            "skills/_shared/messages/base/en.json",
            "skills/_shared/messages/base/neutral.json",
        ):
            (self.root / relative).parent.mkdir(
                parents=True, exist_ok=True
            )  # delivered with the scripts: they report through the shared frame
            shutil.copy2(R / relative, self.root / relative)
        result = subprocess.run(
            [sys.executable, "-B", "scripts/verify/docs.py"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            (0, "not_created"),
            (result.returncode, json.loads(result.stdout)["documentation"]),
            result.stderr,
        )
        self.assertEqual([], list(self.root.rglob("__pycache__")))


class TemplateHashCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / "skills/fictional"
        (self.base / "templates/thing/sync").mkdir(parents=True)
        (self.base / "manifests").mkdir()
        self.template = self.base / "templates/thing/sync/rules.md"
        self.template.write_text("fictional\n")
        self.write(
            {
                "rules.md": {
                    "sha256": hashlib.sha256(b"fictional\n").hexdigest(),
                    "executable": False,
                }
            }
        )  # canonical form

    def write(self, files, removed=()):
        (self.base / "manifests/thing.sync.json").write_text(hashes.render(files, list(removed)))

    def finds(self, code, **facts):
        """The check reports a failure with this code whose facts include these (the paths are given relative to the folder)."""
        found = [(item.code, item.facts) for item in hashes.check(self.root)]
        self.assertTrue(
            any(c == code and all(f.get(k) == v for k, v in facts.items()) for c, f in found),
            (code, facts, found),
        )

    def test_matching_hash_files_pass_and_a_plugin_without_sync_templates_is_untouched(self):
        self.assertEqual([], hashes.check(self.root))
        shutil.rmtree(self.base)
        (self.root / "skills/other/templates/site").mkdir(
            parents=True
        )  # templates without sync/ are not sync structures
        self.assertEqual([], hashes.check(self.root))

    def test_a_changed_template_is_a_finding(self):
        self.template.write_text("changed\n")
        self.finds("SYNC_FILE_CHANGED", file="rules.md")

    def test_an_unlisted_and_a_missing_file_are_findings(self):
        (self.template.parent / "new.md").write_text("x")
        self.finds("SYNC_FILE_UNLISTED", file="new.md")
        (self.template.parent / "new.md").unlink()
        self.template.unlink()
        self.finds("SYNC_FILE_MISSING", file="rules.md")

    def test_a_missing_hash_file_is_a_finding(self):
        (self.base / "manifests/thing.sync.json").unlink()
        self.finds("SYNC_LIST_MISSING", path=str(self.base / "manifests/thing.sync.json"))


if __name__ == "__main__":
    unittest.main()

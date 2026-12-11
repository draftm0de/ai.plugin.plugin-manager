"""R53, R26: a failure of the documentation settings is its finished message, in the language of the person; the check reports the
same message in English as its finding. Fictional repositories in temporary folders; the real scripts run unchanged."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# the scripts also print GitHub annotations when this variable is set, as it is on the CI runner: the tests read the plain result
ENV = {name: value for name, value in os.environ.items() if name != "GITHUB_ACTIONS"}
CHECKS = ROOT / "skills/_shared/scripts/verify"


class DocumentationMessageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / "plugin"
        self.root.mkdir()
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        self.settings = self.root / ".plugins/plugin-manager/docs/documentation.json"
        self.source = self.root.parent / "source"
        self.source.mkdir()
        (self.source / "SKILL.md").write_text(
            "---\nname: fictional-demo\n---\n# Demo\nA fictional test skill.\n"
        )

    def check(self, content):
        self.settings.write_text(json.dumps(content))
        result = subprocess.run(
            [sys.executable, "-B", str(CHECKS / "docs.py"), "--source", str(self.root)],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)["warnings"]

    def test_the_check_reports_each_settings_problem_as_its_finished_message_in_english(
        self,
    ):
        path = str(self.settings)
        cases = (
            (
                {
                    "schema_version": True,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                },
                (
                    f"The verify action could not be completed, because the file {path} has a content this version does not read. Nothing was changed.\n\n"
                    "Please bring the file to the current format (it is never converted automatically)."
                ),
            ),
            (
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["fr"], "default_language": "fr"},
                },
                (
                    "The verify action could not be completed, because the documentation languages are not valid. Nothing was changed.\n\n"
                    "Please select unique languages from de and en and a default language among them."
                ),
            ),
            (
                {
                    "schema_version": 1,
                    "source_skill": "x",
                    "documentation": {"languages": ["en"], "default_language": "en"},
                },
                (
                    f"The verify action could not be completed, because {path} still holds a setting for a single source skill, which this version does not read. Nothing was changed.\n\n"
                    "Please remove that setting; the documentation reads every skill of the repository."
                ),
            ),
        )
        for content, expected in cases:
            with self.subTest(content=content):
                self.assertEqual([expected], self.check(content))

    def test_a_duplicate_entry_in_the_settings_is_reported_as_an_ambiguous_file(self):
        self.settings.write_text('{"schema_version": 1, "schema_version": 1}')
        result = subprocess.run(
            [sys.executable, "-B", str(CHECKS / "docs.py"), "--source", str(self.root)],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertEqual(
            [
                (
                    f"The verify action could not be completed, because the file {self.settings} contains an entry twice or a number that cannot be kept exactly. Nothing was changed.\n\n"
                    "Please correct the file so that every entry appears once and numbers are written plainly. Then run the command again."
                )
            ],
            json.loads(result.stdout)["warnings"],
        )

    def test_the_check_names_the_action_of_its_caller(
        self,
    ):  # without --skill it is verify (the cases above)
        self.settings.write_text('{"schema_version": 1}')
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(CHECKS / "docs.py"),
                "--source",
                str(self.root),
                "--skill",
                "verify",
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertTrue(
            json.loads(result.stdout)["warnings"][0].startswith(
                "The verify action could not be completed, because"
            ),
            result.stdout,
        )

    def test_settings_that_cannot_be_parsed_are_a_coded_warning(self):
        self.settings.write_text("{broken")
        result = subprocess.run(
            [sys.executable, "-B", str(CHECKS / "docs.py"), "--source", str(self.root)],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(
            json.loads(result.stdout)["warnings"][0].startswith(
                f"The verify action could not be completed, because the file {self.settings} has a content this version does not read."
            ),
            result.stdout,
        )

    def test_a_page_that_is_no_readable_text_is_a_coded_warning_and_the_other_pages_are_checked(
        self,
    ):  # R37
        (self.root / "README.md").write_bytes(b"\xff\xfe fictional")
        warnings = self.check(
            {
                "schema_version": 1,
                "documentation": {"languages": ["en"], "default_language": "en"},
            }
        )
        self.assertEqual(
            1,
            len(
                [
                    w
                    for w in warnings
                    if w.startswith(
                        "The verify action could not be completed, because the file %s has a content this version does not read."
                        % (self.root / "README.md")
                    )
                ]
            ),
            warnings,
        )
        self.assertIn(
            ".plugins/plugin-manager/docs/en/concepts.md: missing page", warnings
        )

    def test_the_generator_stops_with_the_finished_message_in_the_language_of_the_person(
        self,
    ):
        self.settings.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "skills/_shared/scripts/documentation.py"),
                "scaffold",
                "--source",
                str(self.source),
                "--output",
                str(self.root),
                "--languages",
                "de",
                "en",
                "--message-language",
                "de",
            ],
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertEqual(1, result.returncode)
        self.assertEqual("", result.stdout)
        self.assertEqual(
            f"Die Aktion docs konnte nicht abgeschlossen werden, weil die gewählten Sprachen von denen in {self.settings} abweichen. Es wurde nichts geändert.\n\n"
            "Bitte verwende entweder die eingetragenen Sprachen oder ändere den Eintrag zuerst selbst. Rufe danach /plugin-manager:docs (in Codex: $plugin-manager:docs) erneut auf.\n",
            result.stderr,
        )


if __name__ == "__main__":
    unittest.main()

"""R51, R37, R26: the findings of the check scripts are worded in the message language of the call, from the message texts; the real
scripts run unchanged on fictional repositories in temporary folders."""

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


class FindingLanguageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / "plugin"
        self.root.mkdir()

    def run_check(self, script, *arguments):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(CHECKS / f"{script}.py"),
                "--source",
                str(self.root),
                *arguments,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        return result.returncode, json.loads(result.stdout)

    def test_the_documentation_check_words_a_missing_page_in_the_language_of_the_call(
        self,
    ):
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        for arguments, page, call in (
            (
                ("--message-language", "de"),
                ".plugins/plugin-manager/docs/en/concepts.md: Seite fehlt",
                "Rufe /plugin-manager:docs (in Codex: $plugin-manager:docs) auf, um die fehlenden Seiten anzulegen; die Texte schreibst du selbst.",
            ),
            (
                (),
                ".plugins/plugin-manager/docs/en/concepts.md: missing page",
                "Run /plugin-manager:docs (in Codex: $plugin-manager:docs) to create the missing pages; write the texts yourself.",
            ),
        ):
            with self.subTest(arguments=arguments):
                code, result = self.run_check("docs", *arguments)
                self.assertEqual(0, code)
                self.assertIn(page, result["warnings"])
                self.assertEqual(call, result["next"])


if __name__ == "__main__":
    unittest.main()

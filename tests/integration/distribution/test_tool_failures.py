"""R26: the test tools and the checks report a failure as a finished message, in the saved language, naming the caller's action."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def run(*arguments):
    return subprocess.run(
        [sys.executable, "-B", *map(str, arguments)], capture_output=True, text=True
    )


class ToolFailureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save_language(self, tag):
        (self.root / ".project").mkdir()
        (self.root / ".project/operator.json").write_text(
            json.dumps({"version": 1, "language": tag})
        )

    def assert_message(self, result, start):
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertTrue(result.stderr.startswith(start), result.stderr)
        for raw in ("usage:", "Traceback", "error:"):
            self.assertNotIn(raw, result.stderr)

    def test_the_test_runner_words_an_invalid_group(self):
        self.assert_message(
            run(ROOT / "scripts/run_tests.py", "--group", "_x", "--message-language", "en"),
            "The test action could not be completed, because the name of the test group is not valid. Nothing was changed.",
        )

    def test_the_case_runner_words_an_unknown_case(self):
        self.assert_message(
            run(
                ROOT / "tests/behavior/run_cases.py",
                "--case",
                "no-such-case",
                "--message-language",
                "en",
            ),
            "The test-behavior action could not be completed, because there is no model case with that name.",
        )

    def test_an_unforeseen_failure_of_a_check_speaks_the_saved_language_and_names_the_calling_action(
        self,
    ):
        self.save_language("de-AT")
        code = (
            "import sys; sys.path.insert(0, sys.argv[1]); import common\nfrom pathlib import Path\n"
            'def operate(args, language, out): raise KeyError("fictional")\n'
            'configure = lambda parser: parser.add_argument("--source", type=Path)\n'
            'sys.exit(common.run_command(sys.argv[1] + "/hashes.py", sys.argv[2:], configure, operate))\n'
        )
        self.assert_message(
            run(
                "-c",
                code,
                ROOT / "skills/_shared/scripts/verify",
                "--source",
                self.root,
                "--skill",
                "verify",
            ),
            "Die Aktion verify konnte nicht abgeschlossen werden, weil die Ursache nicht bekannt ist (ein unerwarteter Fehler). Es wurde nichts geändert.",
        )

    def test_the_findings_of_a_check_name_the_calling_action(self):
        result = run(
            ROOT / "skills/_shared/scripts/standards_check.py",
            "--source",
            self.root,
            "--skill",
            "verify",
        )
        self.assertTrue(
            json.loads(result.stdout)["errors"][0].startswith("The verify action"), result.stdout
        )


if __name__ == "__main__":
    unittest.main()

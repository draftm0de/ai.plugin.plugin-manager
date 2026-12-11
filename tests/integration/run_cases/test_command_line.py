"""R31: the command line of the model-case runner in a plugin copy; no model is started."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support.model_case import CASE

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "tests/behavior/run_cases.py"


class CommandLineTests(unittest.TestCase):
    def test_the_command_line_runs_without_cases_and_lists_cases_without_a_model(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = Path(directory)
            (plugin / "tests/behavior").mkdir(parents=True)
            copy = plugin / "tests/behavior/run_cases.py"
            copy.write_bytes(RUNNER.read_bytes())
            copy.with_name("model_call.py").write_bytes(
                RUNNER.with_name("model_call.py").read_bytes()
            )
            shutil.copytree(
                RUNNER.parents[2] / "skills",
                plugin / "skills",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--list"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual((0, True), (result.returncode, "NOT RUN" in result.stdout))
            (plugin / "tests/fixtures/skills").mkdir(parents=True)
            (plugin / "tests/fixtures/skills/cases.json").write_text(json.dumps([CASE]))
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--list"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(("x", 0), (result.stdout.strip(), result.returncode))
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--message-language", "en"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                (1, True),
                (result.returncode, "no host was named" in result.stderr),
                result.stderr,
            )


if __name__ == "__main__":
    unittest.main()

"""testing.md: a missing test layer reports NOT RUN and never counts as passed; the runner of this repository, fictional tests."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "scripts/run_tests.py"
PASSING = "import unittest\nclass Example(unittest.TestCase):\n    def test_ok(self): pass\n"


class PluginRunnerLayers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "scripts").mkdir()
        shutil.copy2(RUNNER, self.root / "scripts/run_tests.py")
        shutil.copytree(
            ROOT / "skills",
            self.root / "skills",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        (self.root / "tests").mkdir()
        (self.root / "tests/__init__.py").touch()

    def add(self, layer):
        folder = self.root / "tests" / layer
        folder.mkdir()
        (folder / "__init__.py").touch()
        (folder / "test_example.py").write_text(PASSING)

    def run_tests(self, *arguments):
        return subprocess.run(
            [sys.executable, "-B", str(self.root / "scripts/run_tests.py"), *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def test_each_missing_layer_is_named_while_the_present_layers_run(self):
        self.add("unit")
        self.add("contracts")
        result = self.run_tests()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(
            ["NOT RUN: no tests configured for integration"], result.stdout.splitlines()
        )
        self.assertIn("Ran 2 tests", result.stderr)

    def test_a_suite_without_any_layer_names_all_three_and_is_not_a_pass_of_a_group(self):
        result = self.run_tests()
        self.assertEqual(0, result.returncode)
        self.assertEqual(
            [
                "NOT RUN: no tests configured for " + layer
                for layer in ("unit", "integration", "contracts")
            ],
            result.stdout.splitlines(),
        )
        self.assertEqual(1, self.run_tests("--group", "unknown").returncode)

    def test_a_default_run_never_executes_the_native_layer(self):  # R57
        self.add("unit")
        native = self.root / "tests/native"
        native.mkdir()
        (native / "__init__.py").touch()
        marker = self.root / "native-ran.txt"
        (native / "test_marker.py").write_text(
            "from pathlib import Path\nimport unittest\nclass Marker(unittest.TestCase):\n    def test_marker(self):\n"
            '        Path(%r).write_text("ran")\n' % str(marker)
        )
        for arguments in ((), ("--kind", "deterministic")):
            with self.subTest(arguments=arguments):
                result = self.run_tests(*arguments)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertFalse(marker.exists())
                self.assertIn("Ran 1 test", result.stderr)


if __name__ == "__main__":
    unittest.main()

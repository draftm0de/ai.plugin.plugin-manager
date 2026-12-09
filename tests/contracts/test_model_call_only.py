"""R59: a model is started only through model_call; no runner starts claude or codex itself (a version check is allowed)."""

import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SYNC_BEHAVIOR = ROOT / "skills/_shared/templates/plugin/sync/tests/behavior"
START = re.compile(
    r"""(?:subprocess\.\w+|_run|Popen)\(\s*(?:\[\s*)?(?:['"](?:claude|codex)['"]|\w+\s*\+\s*\[?\s*['"](?:claude|codex)['"])"""
)


def runners():
    found = sorted(ROOT.glob("tests/behavior/run_*.py")) + sorted(
        p for p in SYNC_BEHAVIOR.glob("*.py") if p.name != "model_call.py"
    )
    return [p for p in found if p.name.startswith("run_")]


def starts_without_version(text):
    """Lines that start claude or codex directly, except a '--version' call."""
    return [line for line in text.splitlines() if START.search(line) and "--version" not in line]


class ModelCallOnlyContracts(unittest.TestCase):
    def test_there_are_runners_to_check(self):
        names = {p.relative_to(ROOT).as_posix() for p in runners()}
        self.assertIn("tests/behavior/run_cases.py", names)
        self.assertIn("skills/_shared/templates/plugin/sync/tests/behavior/run_cases.py", names)

    def test_no_runner_starts_a_model_itself(self):
        for path in runners():
            with self.subTest(path=path.name):
                self.assertEqual([], starts_without_version(path.read_text(encoding="utf-8")))

    def test_every_runner_asks_through_model_call(self):
        for path in runners():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertRegex(text, r"import model_call|model_call\b")
                self.assertRegex(text, r"model_call\.ask\(|review\.model_call\.ask\(")

    def test_the_detector_finds_a_direct_start_and_allows_a_version_check(self):
        self.assertTrue(
            starts_without_version("done = subprocess.run(['claude', '-p'], text=True)")
        )
        self.assertTrue(starts_without_version("subprocess.run(['codex', 'exec'])"))
        self.assertEqual(
            [], starts_without_version("subprocess.run(['claude', '--version'], text=True)")
        )


if __name__ == "__main__":
    unittest.main()

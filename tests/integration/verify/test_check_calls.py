"""R26, R30: a wrong call of a check script ends as the finished message of the standard (exit 1, no usage text), in the
Manager's own runtime and in the copy a plugin or marketplace repository runs; a check that finds problems stays a result."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / "skills/_shared/templates"
SHARED = (
    "skills/_shared/scripts/messages_base.py",
    "skills/_shared/messages/base/de.json",
    "skills/_shared/messages/base/en.json",
    "skills/_shared/messages/base/neutral.json",
)
SCRIPTS = {
    "plugin": ("structure", "standards", "conventions", "docs", "hashes"),
    "marketplace": ("structure", "standards", "docs"),
}


def call(script, *arguments, cwd):
    return subprocess.run(
        [sys.executable, "-B", str(script), *arguments], cwd=cwd, capture_output=True, text=True
    )


class CheckScriptCalls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def repository(self, kind):
        """What setup delivers to a repository of the kind: its check scripts and the shared frame, from the templates."""
        folder = self.root / ("repo-" + kind)
        shutil.copytree(
            TEMPLATES / kind / "sync/scripts/verify",
            folder / "scripts/verify",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        for relative in SHARED:
            (folder / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEMPLATES / kind / "sync" / relative, folder / relative)
        return folder

    def test_a_wrong_call_is_the_finished_message_in_the_runtime_of_the_manager(self):
        for name in SCRIPTS["plugin"]:
            script = ROOT / "skills/_shared/scripts/verify" / (name + ".py")
            with self.subTest(script=name):
                result = call(script, "--bogus", cwd=self.root)
                self.assertEqual((1, ""), (result.returncode, result.stdout))
                self.assertTrue(
                    result.stderr.startswith(
                        "The verify action could not be completed, because the call is incomplete or contains an unknown option."
                    ),
                    result.stderr,
                )
                self.assertIn(
                    "Then call /plugin-manager:verify (in Codex: $plugin-manager:verify) again.",
                    result.stderr,
                )
                self.assertNotIn("usage:", result.stderr)
                german = call(script, "--message-language", "de", "--bogus", cwd=self.root)
                self.assertEqual(1, german.returncode)
                self.assertIn("konnte nicht abgeschlossen werden", german.stderr)

    def test_a_wrong_call_is_the_finished_message_in_the_copy_of_a_repository(self):
        for kind, names in SCRIPTS.items():
            folder = self.repository(kind)
            for name in names:
                with self.subTest(kind=kind, script=name):
                    result = call(
                        folder / "scripts/verify" / (name + ".py"), "--source", cwd=self.root
                    )
                    self.assertEqual((1, ""), (result.returncode, result.stdout))
                    self.assertTrue(
                        result.stderr.startswith(
                            "The verify action could not be completed, because the call is incomplete"
                        ),
                        result.stderr,
                    )
                    self.assertNotIn(
                        "Then call", result.stderr
                    )  # a repository's make target is no skill to call
                    self.assertNotIn("usage:", result.stderr)

    def test_a_check_that_finds_problems_is_a_result_with_exit_1_not_a_failure(self):
        folder = self.repository("marketplace")
        empty = self.root / "empty"
        empty.mkdir()
        result = call(folder / "scripts/verify/structure.py", "--source", str(empty), cwd=self.root)
        self.assertEqual(1, result.returncode)
        self.assertEqual("", result.stderr)
        self.assertFalse(json.loads(result.stdout)["valid"])

    def test_a_missing_option_value_and_an_unknown_kind_are_wrong_calls_too(self):
        folder = self.repository("plugin")
        for arguments in (("--source",), ("--kind", "neither")):
            result = call(folder / "scripts/verify/standards.py", *arguments, cwd=self.root)
            self.assertEqual((1, ""), (result.returncode, result.stdout), arguments)
            self.assertNotIn("usage:", result.stderr)


if __name__ == "__main__":
    unittest.main()

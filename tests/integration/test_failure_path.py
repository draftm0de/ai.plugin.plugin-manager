"""R26, R30: every entry file of the Manager reports an invalid call through the one command frame."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENTRIES = {
    "setup": (
        "skills/_shared/scripts/workflows.py",
        "skills/setup/scripts/prerequisites.py",
        "skills/setup/scripts/setup_state.py",
    ),
    "modify": ("skills/modify/scripts/modify.py",),
    "skill": ("skills/skill/scripts/skill.py",),
    "docs": ("skills/_shared/scripts/documentation.py",),
    "verify": (
        "skills/_shared/scripts/plugin_audit.py",
        "skills/_shared/scripts/standards_check.py",
        "skills/_shared/scripts/verify/structure.py",
        "skills/_shared/scripts/verify/standards.py",
        "skills/_shared/scripts/verify/docs.py",
        "skills/_shared/scripts/verify/conventions.py",
        "skills/_shared/scripts/verify/hashes.py",
    ),
}


class InvalidCallTests(unittest.TestCase):
    def test_an_invalid_call_ends_with_the_finished_message_and_exit_1_in_every_entry_file(self):
        for action, entries in ENTRIES.items():
            for entry in entries:
                for language, headline in (
                    (
                        "en",
                        "The %s action could not be completed, because the call is incomplete or contains an unknown option."
                        % action,
                    ),
                    (
                        "de",
                        "Die Aktion %s konnte nicht abgeschlossen werden, weil der Aufruf unvollständig ist"
                        % action,
                    ),
                ):
                    with self.subTest(entry=entry, language=language):
                        result = subprocess.run(
                            [
                                sys.executable,
                                "-B",
                                str(ROOT / entry),
                                "--no-such-option",
                                "x",
                                "--message-language",
                                language,
                            ],
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(1, result.returncode, result.stderr)
                        self.assertEqual("", result.stdout)
                        self.assertTrue(result.stderr.startswith(headline), result.stderr)
                        for raw in ("usage:", "Traceback", "error:", "[Technical"):
                            self.assertNotIn(raw, result.stderr)


if __name__ == "__main__":
    unittest.main()

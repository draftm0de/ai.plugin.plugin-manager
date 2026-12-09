"""R26, R30: every entry file starts its work through the command frame, and nothing builds a failure a second way."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
ENTRY_FILES = (
    "_shared/scripts/workflows.py",
    "_shared/scripts/documentation.py",
    "_shared/scripts/plugin_audit.py",
    "_shared/scripts/standards_check.py",
    "modify/scripts/modify.py",
    "skill/scripts/skill.py",
    "setup/scripts/prerequisites.py",
    "setup/scripts/state/cli.py",
)
REMOVED = (
    "report_failure",
    "CONFLICT_CODES",
    "parser.error",
    "def explain",
    "messages.explain",
    "messages.classify",
    "WriteFailure",
    "class Conflict",
    "Technical details",
)


def runtime_files():
    return [
        path for path in SKILLS.rglob("*.py") if "templates" not in path.relative_to(SKILLS).parts
    ]


class OneFailurePathTests(unittest.TestCase):
    def test_every_entry_file_starts_through_the_frame(self):
        for relative in ENTRY_FILES:
            self.assertIn("messages_base.run(", (SKILLS / relative).read_text(), relative)

    def test_every_check_script_and_the_language_helper_start_through_the_frame(self):
        for name in ("structure", "standards", "conventions", "docs", "hashes"):
            text = (SKILLS / "_shared/scripts/verify" / (name + ".py")).read_text()
            self.assertIn("run_command(__file__, argv, add_arguments, operate)", text, name)
            self.assertNotIn("argparse", text, name)
        self.assertIn(
            "messages_base.run(", (SKILLS / "_shared/scripts/operator_language.py").read_text()
        )
        self.assertNotIn("argparse", (SKILLS / "_shared/scripts/operator_language.py").read_text())

    def test_no_second_way_to_report_a_failure_is_left(self):
        for path in runtime_files():
            text = path.read_text()
            for name in REMOVED:
                self.assertNotIn(name, text, "%s still has %s" % (path.relative_to(ROOT), name))

    def test_the_options_of_the_message_language_have_one_name(self):
        for path in runtime_files():
            self.assertIsNone(
                re.search(r"add_argument\('--language'[^)]*message", path.read_text()), path
            )
        self.assertNotIn("explain", (SKILLS / "setup/scripts/state/cli.py").read_text())

    def test_the_state_helper_answers_only_with_results_and_prints_failures_through_the_frame(self):
        text = (SKILLS / "setup/scripts/state/cli.py").read_text()
        self.assertNotIn("print(", text)
        self.assertNotIn("'ok': False", text)


if __name__ == "__main__":
    unittest.main()

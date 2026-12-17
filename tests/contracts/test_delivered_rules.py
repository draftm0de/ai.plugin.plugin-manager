"""The rules that setup delivers hold no duty to use a module: only `messages.md`, which belongs to the module messages,
names the module paths and the module names in code quotes."""

import re
import unittest
from pathlib import Path

from tests.support.ensure_fixture import MODULE_RULE, RULES, RULES_FOLDER

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "skills/setup/templates/sync" / RULES_FOLDER
CODE_QUOTE = re.compile(r"`([^`\n]+)`")
MODULE_NAME = re.compile(r"\b(messages|ensure)\b")


def rule_files():
    return sorted(
        path.relative_to(ROOT / "skills/setup/templates/sync").as_posix()
        for path in FOLDER.glob("*.md")
    )


class DeliveredRulesTests(unittest.TestCase):
    def test_the_rule_files_are_the_two_neutral_ones_and_the_one_of_the_module(self):
        self.assertEqual(sorted([*RULES, MODULE_RULE]), rule_files())

    def test_no_rule_outside_messages_names_a_module_path_or_a_module_in_code_quotes(self):
        others = [name for name in rule_files() if name != MODULE_RULE]
        self.assertTrue(others)
        for name in others:
            text = (ROOT / "skills/setup/templates/sync" / name).read_text(encoding="utf-8")
            with self.subTest(rule=name):
                self.assertNotIn("skills/_plugins", text)
                for quoted in CODE_QUOTE.findall(text):
                    self.assertIsNone(MODULE_NAME.search(quoted), quoted)

    def test_the_rule_of_the_module_names_the_module_and_its_path(self):
        text = (ROOT / "skills/setup/templates/sync" / MODULE_RULE).read_text(encoding="utf-8")
        self.assertIn("skills/_plugins/plugin-manager/messages/README.md", text)
        self.assertIn("`messages`", text)

    def test_the_neutral_rules_follow_the_communication_standard_and_hold_no_form_of_address(self):
        general = (ROOT / "skills/setup/templates/sync" / RULES[0]).read_text(encoding="utf-8")
        self.assertIn("communication standard", general)
        self.assertIsNone(re.search(r"\bdu\b", general))
        self.assertNotIn("informal form", general)


if __name__ == "__main__":
    unittest.main()

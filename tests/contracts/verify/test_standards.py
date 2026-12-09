"""R31, R56, R57, R59: what the delivered standards say, and that the Manager follows them itself."""

import unittest
from pathlib import Path

from tests.support.delivery import verify as skill_verify

R = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
NAMES = ("coding.md", "messages.md", "testing.md", "skills.md", "documents.md")
SOURCE = R / "skills/_shared/templates/plugin/sync/docs/standards"


class StandardsTextTests(unittest.TestCase):
    def test_the_skill_standard_says_when_a_skill_writes_on_the_order_and_when_it_asks_first(
        self,
    ):  # R56
        text = " ".join((SOURCE / "skills.md").read_text().split())
        self.assertIn(
            "A concrete order is the person's approval for exactly the change it names", text
        )
        self.assertIn("writes it without asking again", text)
        self.assertIn("asks first and waits for an explicit yes", text)
        for case in (
            "a script changes files the order does not make evident",
            "the person's own content would be lost",
            "an effect the order does not name leaves the working copy (commit, push, publishing, installation)",
            "Costs are always confirmed",
        ):
            self.assertIn(case, text)
        self.assertNotIn("shows the consequences first and writes only after an explicit yes", text)

    def test_the_layers_are_separated_by_what_is_checked_and_with_what(self):  # R57, R31, R59
        text = " ".join((SOURCE / "testing.md").read_text().split())
        for sentence in (
            "| `tests/native/` | a real external tool, such as npm or a host command that asks no model | isolated profiles; no model, no sign-in |",
            "Whenever a model answers, a host run included, it is a model test under `tests/behavior/`.",
            "No test and no runner reads the live web",
            "what a plugin does for the person, such as searching, reading or crawling websites, is not restricted",
            "A model is started only through the managed `tests/behavior/model_call.py`.",
            "A plugin may have runners of its own beside it",
            "Reading is not restricted there, and every such run says so.",
        ):
            self.assertIn(sentence, text)
        self.assertIn(
            "`make test` runs unit, integration and contracts only, never native or model tests",
            text,
        )

    def test_the_manager_follows_its_own_standards_and_all_copies_of_the_verifier_agree(self):
        for name in NAMES:
            self.assertEqual(
                (SOURCE / name).read_bytes(), (R / "docs/standards" / name).read_bytes(), name
            )
        self.assertTrue(skill_verify.verify(R, "plugin")["structure_valid"])


if __name__ == "__main__":
    unittest.main()

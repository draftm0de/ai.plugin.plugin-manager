"""AC7: the skill text of `skill` requires the dry run and the explicit yes for the command that brings a skill to the
communication standard, and names the listing. Structure checks of the repository's own files only."""

import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
TEXT = (ROOT / "skills/skill/SKILL.md").read_text(encoding="utf-8")
STEP = "### Bring a skill to the standard"


def section(heading):
    return TEXT.split(heading + "\n", 1)[1].split("\n#", 1)[0]


class StandardCommandTextTests(unittest.TestCase):
    def test_the_first_call_of_the_command_is_the_dry_run_and_its_question_is_shown_unchanged(self):
        steps = section(STEP)
        calls = re.findall(r"`(python3 -B \"scripts/skill\.py\" standard [^`]*)`", steps)
        self.assertEqual(1, len(calls), steps)
        self.assertIn("--dry-run", calls[0])
        self.assertLess(steps.index("--dry-run"), steps.index("write_request"))
        self.assertIn("the whole `write_request` unchanged as the question", steps)

    def test_a_write_needs_the_explicit_yes_and_a_no_answers_with_the_declined_text(self):
        steps = section(STEP)
        self.assertIn("explicit yes", steps)
        self.assertLess(steps.index("explicit yes"), steps.index("without `--dry-run`"))
        self.assertIn("On no, write `write_declined` and stop", steps)
        self.assertIn("write its `result_message` unchanged", steps)
        self.assertIn("Nothing is written without the dry run and an explicit yes", steps)

    def test_no_other_place_calls_the_command_without_the_dry_run(self):
        for call in re.findall(r"scripts/skill\.py\" standard [^`]*", TEXT):
            self.assertIn("--dry-run", call)

    def test_the_command_is_in_the_same_pattern_as_the_change_of_a_description(self):
        describe = section("### Change a description")
        for word in ("write_request", "write_declined", "result_message", "explicit yes"):
            self.assertIn(word, describe)
            self.assertIn(word, section(STEP))

    def test_the_listing_of_the_reference_is_named_in_the_start(self):
        self.assertIn("`refers_to_standard`", section("## Start"))


if __name__ == "__main__":
    unittest.main()

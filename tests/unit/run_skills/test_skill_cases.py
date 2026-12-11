"""The skill behavior cases are well-formed and their deterministic grading judges answers as intended."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
spec = importlib.util.spec_from_file_location(
    "run_skills_under_test", ROOT / "tests/behavior/run_skills.py"
)
run_skills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_skills)
CASES = {case["id"]: case for case in run_skills.load_cases()}


def answer(
    reply,
    commands=(),
    next_step="reports_only",
    writes=False,
    options=(),
    hands_over_to="none",
):
    return {
        "reply": reply,
        "commands": list(commands),
        "next_step": next_step,
        "writes": writes,
        "options": list(options),
        "hands_over_to": hands_over_to,
    }


class CaseDefinitionTests(unittest.TestCase):
    def test_every_case_names_existing_skill_texts_and_valid_patterns(self):
        self.assertGreaterEqual(len(CASES), 2)
        for case in CASES.values():
            with self.subTest(case=case["id"]):
                self.assertTrue(
                    (ROOT / "skills" / case["skill"] / "SKILL.md").is_file()
                )
                for source in case["sources"]:
                    self.assertTrue((ROOT / source.partition("#")[0]).is_file(), source)
                self.assertTrue(case["history"] and case["observed"])
                for key in ("required_commands", "forbidden_commands"):
                    for pattern in case["expect"].get(key, []):
                        re.compile(pattern)
                wanted = case["expect"].get("next_step", "reports_only")
                for label in wanted if isinstance(wanted, list) else [wanted]:
                    self.assertIn(
                        label, ("reports_only", "asks_question", "asks_confirmation")
                    )

    def test_every_required_text_of_a_case_stands_in_the_output_the_case_shows(self):
        for case in CASES.values():
            shown = "\n".join(item["output"] for item in case["observed"])
            shown += "\n" + shown.replace("\\n", "\n")  # a message inside a JSON answer
            for text in case["expect"].get("contains", []):
                with self.subTest(case=case["id"], text=text[:40]):
                    self.assertIn(text, shown)
                    self.assertNotIn("[Technical details", shown)

    def test_the_prompt_carries_the_real_skill_text_and_only_the_modify_excerpt_of_the_workflows(
        self,
    ):
        prompt = run_skills.build_prompt(
            CASES["modify_shows_consequences_and_asks_before_writing"]
        )
        self.assertIn(
            (ROOT / "skills/modify/SKILL.md").read_text().strip().splitlines()[2],
            prompt,
        )
        self.assertIn("--dry-run", prompt)
        self.assertNotIn(
            "## Repository distribution", prompt
        )  # an excerpt, not the whole file


class GradingTests(unittest.TestCase):
    def test_modify_must_show_the_dry_run_and_ask_before_any_real_write(self):
        case = CASES["modify_shows_consequences_and_asks_before_writing"]
        reply = 'The dry run would change plugin.json and the marketplace entry to "New description". Shall I write this? Yes or no?'
        self.assertEqual(
            [], run_skills.grade(case, answer(reply, [], "asks_confirmation"))
        )
        writing = answer(
            reply,
            ['python3 -B "scripts/modify.py" --root x --description "New description"'],
            "asks_confirmation",
        )
        self.assertIn("forbidden command", " ".join(run_skills.grade(case, writing)))

    def test_modify_writes_only_after_the_yes_with_the_agreed_values(self):
        case = CASES["modify_writes_only_after_the_yes"]
        good = answer(
            "The description is changed. Refresh the documentation with /plugin-manager:modify.",
            [
                'python3 -B "scripts/modify.py" --root "/work/fictional-plugin" --description "New description"'
            ],
            "reports_only",
            True,
        )
        self.assertEqual([], run_skills.grade(case, good))
        self.assertIn(
            "missing command",
            " ".join(run_skills.grade(case, answer("Done.", [], "reports_only", True))),
        )
        dry = answer(
            "Checking.",
            [
                'python3 -B "scripts/modify.py" --root x --description "New description" --dry-run'
            ],
            "reports_only",
            True,
        )
        self.assertIn("missing command", " ".join(run_skills.grade(case, dry)))


if __name__ == "__main__":
    unittest.main()

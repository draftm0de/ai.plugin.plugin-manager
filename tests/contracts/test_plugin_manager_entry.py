"""Skill text evidence for setup; documents instructions, not model/host behavior."""

import json
import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SETUP = ROOT / "skills/setup"
FLOWS = ("change-language", "existing", "language", "marketplace", "new")
INTRODUCTIONS = (
    "intro_plugin",
    "intro_license",
    "intro_skill",
    "intro_files",
    "intro_marketplace",
)


def flow(name):
    return (SETUP / "flows" / (name + ".md")).read_text(encoding="utf-8")


class SetupTextTests(unittest.TestCase):
    def setUp(self):
        self.skill = (SETUP / "SKILL.md").read_text(encoding="utf-8")

    def test_setup_has_only_the_flows_for_new_and_existing_repositories(self):  # R64
        self.assertEqual(
            sorted(FLOWS), sorted(path.stem for path in (SETUP / "flows").glob("*.md"))
        )
        for needle in ("flows/existing.md", "flows/marketplace.md", "flows/new.md"):
            self.assertIn(needle, self.skill)

    def test_a_new_plugin_is_asked_in_blocks_and_written_only_after_all_of_them(
        self,
    ):  # R64
        text = flow("new")
        order = [
            text.index(needle)
            for needle in (
                'create.py" check',
                "`intro_plugin`",
                "`intro_license`",
                "`intro_skill`",
                "`first_skill`",
                'create.py" plugin',
            )
        ]
        self.assertEqual(sorted(order), order)
        self.assertIn("`intro_marketplace`", text)
        self.assertIn("`intro_files`", flow("existing"))

    def test_every_block_has_its_introduction_in_both_languages_and_no_flow_copies_it(
        self,
    ):  # R64
        for language in ("de", "en"):
            catalogue = json.loads(
                (ROOT / (f"skills/_shared/messages/plugin/{language}.json")).read_text(
                    encoding="utf-8"
                )
            )["questions"]
            for key in INTRODUCTIONS:
                with self.subTest(language=language, introduction=key):
                    wording = catalogue[key]["question"]
                    self.assertTrue(wording.startswith("**"), wording)
                    for name in FLOWS:
                        self.assertNotIn(wording, flow(name))

    def test_relative_references_in_skill_and_flows_resolve_to_existing_files(self):
        checked = 0
        for source in [SETUP / "SKILL.md", *sorted((SETUP / "flows").glob("*.md"))]:
            for reference in re.findall(
                r"`(\.\./[^`\s]+)`", source.read_text(encoding="utf-8")
            ):
                checked += 1
                self.assertTrue(
                    (source.parent / reference).exists(), source.name + ": " + reference
                )
        self.assertGreater(checked, 4)

    def test_the_language_flow_asks_alone_and_saves_only_after_an_answer(self):  # R9
        text = flow("language")
        self.assertIn("Ask alone", text)
        self.assertIn("wait for an actual answer", text)

    def test_setup_routes_the_explicit_language_change_to_its_own_flow(self):  # R9
        for needle in (
            "flows/change-language.md",
            "explicit change of a saved language",
            "is no such request",
        ):
            self.assertIn(needle, self.skill)
        text = flow("change-language")
        for needle in (
            "change-language --target",
            "only when the person explicitly asks",
            "question `language`",
            "only that project",
            "writes only `.plugins/operator.json`",
            "`result_message` unchanged",
            "Content and documentation languages stay independent",
        ):
            self.assertIn(needle, text)

    def test_setup_never_commits_or_publishes(self):
        for needle in (
            "Never the installed Manager",
            "Never commit, push, install or publish",
        ):
            self.assertIn(needle, self.skill)

    def test_specialist_skills_call_no_writing_setup_operation(self):
        # R23: no other skill calls a writing operation of the former setup
        for name in ("docs", "verify"):
            skill = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for writer in (
                'setup_state.py" setup',
                'setup_state.py" record',
                'setup_state.py" sync',
                'setup_state.py" language',
            ):
                self.assertNotIn(writer, skill)


if __name__ == "__main__":
    unittest.main()

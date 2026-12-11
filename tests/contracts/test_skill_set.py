"""R23: the Manager has exactly the public skills setup, docs, modify, skill and verify; the call selects the instructions."""

import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SKILLS = {"setup", "docs", "modify", "skill", "verify"}
REMOVED_SKILLS = ("plugin-manager", "update", "publish")


def text(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class SkillSetTests(unittest.TestCase):
    def test_exactly_five_public_skills_each_named_like_its_folder(self):
        entries = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(SKILLS, {p.parent.name for p in entries})
        for path in entries:
            self.assertEqual(
                path.parent.name,
                re.search(r"^name: (.+)$", path.read_text(), re.MULTILINE)[1],
            )
        self.assertFalse((ROOT / "skills/_shared/SKILL.md").exists())

    def test_former_skills_do_not_exist_and_have_no_alias(self):
        for name in REMOVED_SKILLS:
            self.assertFalse((ROOT / "skills" / name).exists(), name)

    def test_the_skills_need_no_command_files(self):
        self.assertFalse((ROOT / "commands").exists())

    def test_the_kind_is_never_a_call_argument(self):
        for name in ("setup", "docs", "modify", "skill"):
            head = text(f"skills/{name}/SKILL.md").split("---")[1]
            self.assertNotIn("kind", head.lower(), name)
        verify = text("skills/verify/SKILL.md")
        self.assertIn("--kind auto", verify)
        self.assertIn(
            "--kind", verify.replace("--kind auto", "")
        )  # explicit --kind stays possible

    def test_only_the_structure_check_accepts_kind_and_verify_passes_none_of_its_own(
        self,
    ):  # R23
        accepting = {
            p.name
            for p in (ROOT / "skills/_shared/scripts/verify").glob("*.py")
            if re.search(
                r"add_argument\(\s*['\"]--kind['\"]", p.read_text(encoding="utf-8")
            )
        }
        self.assertEqual({"structure.py"}, accepting)
        for call in re.findall(r"`(python3 -B [^`]*)`", text("skills/verify/SKILL.md")):
            if "--kind" in call:
                self.assertIn("--kind auto", call)

    def test_modify_names_the_checks_after_a_rename_as_hints_and_runs_none_of_them(
        self,
    ):  # R24
        after = (
            text("skills/modify/SKILL.md")
            .split("### After a rename", 1)[1]
            .split("\n## ", 1)[0]
        )
        self.assertIn("so modify never runs it", after)
        self.assertIn("the rename is reported as made, not as checked", after)
        self.assertNotIn("Do not report a rename as done", after)

    def test_skills_reference_only_existing_shared_files(self):
        for path in (ROOT / "skills").glob("*/SKILL.md"):
            for relative in re.findall(r"`(\.\./_shared/[^`\s]+)", path.read_text()):
                self.assertTrue(
                    (path.parent / relative).exists(),
                    f"{path.parent.name}: {relative}",
                )

    def test_docs_and_modify_have_no_gate_and_run_on_any_repository(self):  # R23
        for name in ("docs", "modify"):
            skill = text(f"skills/{name}/SKILL.md")
            with self.subTest(skill=name):
                self.assertIn("No gate", skill)
                self.assertNotIn("gate.md", skill)

    def test_skill_has_no_gate_because_its_helper_checks_the_folder_itself(self):  # R62
        skill = text("skills/skill/SKILL.md")
        self.assertIn("scripts/skill.py", skill)
        self.assertNotIn('setup_state.py" gate', skill)
        self.assertNotIn("flows/gate.md", skill)

    def test_verify_stays_read_only_and_needs_no_setup(self):  # R23
        verify = text("skills/verify/SKILL.md")
        for needle in (
            "read-only",
            "No repairs, code execution or tests during verify",
            "No gate",
        ):
            self.assertIn(needle, verify)
        self.assertNotIn('setup_state.py" status', verify)
        for writer in ("workflows.py", 'setup_state.py" setup', " record ", " sync --"):
            self.assertNotIn(writer, verify)

    def test_only_setup_writes_configuration_skeleton_and_sync(self):
        for name in ("docs", "modify", "skill", "verify"):
            skill = text(f"skills/{name}/SKILL.md")
            for writer in (
                'setup_state.py" setup',
                'setup_state.py" record',
                'setup_state.py" sync',
            ):
                self.assertNotIn(writer, skill, name)

    def test_every_skill_and_failure_flow_follows_the_plain_message_rules(self):  # R25
        rules = text("skills/_shared/references/messages.md")
        for needle in (
            "message-standard.md",
            "../messages/",
            "The wording is not yours",
            "Unknown causes",
            "Never invent a cause",
            "`technical_details`",
            "messages/base.py",
            "--message-language",
            "unchanged",
        ):
            self.assertIn(needle, rules)
        self.assertTrue(
            (ROOT / "skills/_shared/references/message-standard.md").is_file()
        )
        # the layout stays in the standard: neither the reference, a skill, a flow nor WORKFLOWS.md repeats it (skills.md)
        repeated = (
            "Mandatory structure",
            "No labels",
            "no list letters",
            "could not be completed, because",
            "Führe aus",
            'German uses "du"',
            "no raw error text",
            "two short paragraphs",
            "no technical terms",
            "name both",
        )
        for path in (
            [
                "skills/_shared/references/messages.md",
                "skills/_shared/WORKFLOWS.md",
            ]
            + [f"skills/{n}/SKILL.md" for n in SKILLS]
            + [f"skills/setup/flows/{f}.md" for f in ("language", "existing", "new")]
        ):
            body = text(path)
            for phrase in repeated:
                self.assertNotIn(phrase, body, (path, phrase))
        for name in SKILLS:
            self.assertIn(
                "../_shared/references/messages.md",
                text(f"skills/{name}/SKILL.md"),
                name,
            )
        for flow in ("language", "existing", "new", "change-language"):
            self.assertIn(
                "_shared/references/messages.md",
                text(f"skills/setup/flows/{flow}.md"),
                flow,
            )

    def test_setup_description_says_it_may_be_called_repeatedly(self):
        description = text("skills/setup/SKILL.md").split("---")[1]
        self.assertIn("repeatedly", description)


if __name__ == "__main__":
    unittest.main()

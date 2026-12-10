"""R23: the Manager has exactly the public skills setup, docs, modify, skill and verify; the call selects the instructions."""

import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SKILLS = {"setup", "docs", "modify", "skill", "verify"}
REMOVED_SKILLS = ("plugin-manager", "update", "publish")
REMOVED_COMMANDS = ("plugin-manager", "update", "publish", "plugin-verify", "marketplace-verify")
GATED = ("modify",)  # stop with a pointer to setup when `next` is not ready


def text(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class SkillSetTests(unittest.TestCase):
    def test_exactly_five_public_skills_each_named_like_its_folder(self):
        entries = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(SKILLS, {p.parent.name for p in entries})
        for path in entries:
            self.assertEqual(
                path.parent.name, re.search(r"^name: (.+)$", path.read_text(), re.M)[1]
            )
        self.assertFalse((ROOT / "skills/_shared/SKILL.md").exists())

    def test_former_skills_and_commands_do_not_exist_and_have_no_alias(self):
        for name in REMOVED_SKILLS:
            self.assertFalse((ROOT / "skills" / name).exists(), name)
        for name in REMOVED_COMMANDS:
            self.assertFalse((ROOT / "commands" / (name + ".md")).exists(), name)

    def test_every_skill_has_one_command_that_routes_to_it(self):
        self.assertEqual(
            {name + ".md" for name in SKILLS}, {p.name for p in (ROOT / "commands").glob("*.md")}
        )
        for name in SKILLS:
            self.assertIn(
                "${CLAUDE_PLUGIN_ROOT}/skills/%s/SKILL.md" % name, text("commands/%s.md" % name)
            )
            self.assertIn("never the installed plugin directory", text("commands/%s.md" % name))

    def test_the_kind_is_never_a_call_argument(self):
        for name in ("setup", "docs", "modify", "skill"):
            head = text("commands/%s.md" % name).split("---")[1]
            self.assertNotIn("kind", head.lower(), name)
        verify = text("skills/verify/SKILL.md")
        self.assertIn("--kind auto", verify)
        self.assertIn("--kind", verify.replace("--kind auto", ""))  # explicit --kind stays possible

    def test_only_the_three_check_scripts_accept_kind_and_verify_passes_none_of_its_own(
        self,
    ):  # R23
        scripts = sorted((ROOT / "skills/_shared/scripts/verify").glob("*.py")) + [
            ROOT / "skills/_shared/scripts/standards_check.py"
        ]
        accepting = {
            p.name
            for p in scripts
            if re.search(r"add_argument\(\s*['\"]--kind['\"]", p.read_text(encoding="utf-8"))
        }
        self.assertEqual({"structure.py", "standards.py", "standards_check.py"}, accepting)
        for name in ("verify",):
            for call in re.findall(r"`(python3 -B [^`]*)`", text("skills/%s/SKILL.md" % name)):
                if "--kind" in call:
                    self.assertEqual(("verify", True), (name, "--kind auto" in call), call)

    def test_modify_names_the_checks_after_a_rename_as_hints_and_runs_none_of_them(self):  # R24
        after = (
            text("skills/modify/SKILL.md").split("### After a rename", 1)[1].split("\n## ", 1)[0]
        )
        self.assertIn("so modify never runs it", after)
        self.assertIn("the rename is reported as made, not as checked", after)
        self.assertNotIn("Do not report a rename as done", after)

    def test_skills_reference_only_existing_shared_files(self):
        for path in (ROOT / "skills").glob("*/SKILL.md"):
            for relative in re.findall(r"`(\.\./_shared/[^`\s]+)", path.read_text()):
                self.assertTrue(
                    (path.parent / relative).exists(), "%s: %s" % (path.parent.name, relative)
                )

    def test_docs_has_no_gate_and_runs_on_any_repository(self):  # R23
        docs = text("skills/docs/SKILL.md")
        self.assertIn("No gate", docs)
        self.assertNotIn("gate.md", docs)

    def test_gated_skills_check_status_and_point_to_setup(self):
        for name in GATED:
            skill = text("skills/%s/SKILL.md" % name)
            with self.subTest(skill=name):
                self.assertIn("gate", skill)
                self.assertIn("/plugin-manager:setup", skill)
                self.assertIn("writes nothing", skill)
        self.assertTrue((ROOT / "skills/_shared/flows/gate.md").is_file())
        gate = text("skills/_shared/flows/gate.md")
        for needle in (
            "setup_state.py",
            "gate --target",
            "`ready`",
            "/plugin-manager:setup",
            "writes nothing",
            "else English",
            "--message-language",
            "never guess a language",
            "--action",
            "finished text",
            "Do not translate, shorten or reword it",
            "`run_setup`",
            'setup_state.py" questions --target',
            "hand over to the skill `setup`",
        ):
            self.assertIn(needle, gate)

    def test_skill_has_no_gate_because_its_helper_checks_the_folder_itself(self):  # R62
        skill = text("skills/skill/SKILL.md")
        self.assertIn("scripts/skill.py", skill)
        self.assertNotIn('setup_state.py" gate', skill)
        self.assertNotIn("flows/gate.md", skill)

    def test_verify_stays_read_only_and_reports_pending_setup_as_finding(self):
        verify = text("skills/verify/SKILL.md")
        for needle in ("read-only", "No repairs, code execution or tests during verify", "finding"):
            self.assertIn(needle, verify)
        for writer in ("workflows.py", 'setup_state.py" setup', " record ", " sync --"):
            self.assertNotIn(writer, verify)

    def test_only_setup_writes_configuration_skeleton_and_sync(self):
        for name in ("docs", "modify", "skill", "verify"):
            skill = text("skills/%s/SKILL.md" % name)
            for writer in (
                'setup_state.py" setup',
                'setup_state.py" record',
                'setup_state.py" sync',
            ):
                self.assertNotIn(writer, skill, name)
        self.assertTrue((ROOT / "skills/setup/flows").is_dir())
        for name in ("configure", "marketplace", "associate"):
            self.assertTrue((ROOT / "skills/setup/flows" / (name + ".md")).is_file(), name)

    def test_every_skill_and_failure_flow_follows_the_plain_message_rules(self):  # R25
        rules = text("skills/_shared/references/messages.md")
        for needle in (
            "../templates/plugin/sync/docs/standards/messages.md",
            "docs/standards/messages.md",
            "../messages/",
            "The wording is not yours",
            "Unknown causes",
            "Never invent a cause",
            "`technical_details`",
            "messages_base.py",
            "--message-language",
            "unchanged",
        ):
            self.assertIn(needle, rules)
        self.assertTrue(
            (ROOT / "skills/_shared/templates/plugin/sync/docs/standards/messages.md").is_file()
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
                "skills/_shared/flows/gate.md",
            ]
            + ["skills/%s/SKILL.md" % n for n in SKILLS]
            + [
                "skills/setup/flows/%s.md" % f
                for f in (
                    "language",
                    "skeleton",
                    "sync",
                    "configure",
                    "marketplace",
                    "associate",
                    "entry",
                )
            ]
        ):
            body = text(path)
            for phrase in repeated:
                self.assertNotIn(phrase, body, (path, phrase))
        for name in SKILLS:
            self.assertIn(
                "../_shared/references/messages.md", text("skills/%s/SKILL.md" % name), name
            )
        for flow in (
            "language",
            "skeleton",
            "sync",
            "configure",
            "marketplace",
            "associate",
            "entry",
        ):
            self.assertIn(
                "_shared/references/messages.md", text("skills/setup/flows/%s.md" % flow), flow
            )
        self.assertIn("messages.md", text("skills/_shared/flows/gate.md"))

    def test_setup_description_says_it_may_be_called_repeatedly(self):
        description = text("skills/setup/SKILL.md").split("---")[1]
        self.assertIn("repeatedly", description)


if __name__ == "__main__":
    unittest.main()

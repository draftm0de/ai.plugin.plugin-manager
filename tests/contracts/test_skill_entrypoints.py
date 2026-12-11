"""Public skill inventory and the shared resources the skills point to."""

import json
import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
NAMES = {"setup", "docs", "modify", "skill", "verify"}


class SkillEntrypointTests(unittest.TestCase):
    def check_inventory(self, root):
        entries = list((root / "skills").glob("*/SKILL.md"))
        self.assertEqual(NAMES, {p.parent.name for p in entries})
        for path in entries:
            text = path.read_text()
            self.assertEqual(
                path.parent.name, re.search(r"^name: (.+)$", text, re.MULTILINE)[1]
            )
            self.assertIn("../_shared/WORKFLOWS.md", text)
            self.assertIn(
                "../_shared/references/operator-language.md", text, path
            )  # every public skill loads the language rules (R9)
            for relative in re.findall(r"`(\.\./_shared/[^`]+)`", text):
                self.assertTrue(
                    (path.parent / relative.split(" ", 1)[0]).is_file(), relative
                )
        self.assertFalse((root / "skills/_shared/SKILL.md").exists())
        for relative in (
            "WORKFLOWS.md",
            "scripts/repo.py",
            "scripts/verify/__init__.py",
            "scripts/documentation.py",
        ):
            self.assertTrue((root / "skills/_shared" / relative).is_file(), relative)

    def test_source_has_exactly_five_public_skills(self):
        self.check_inventory(ROOT)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(
            "./skills/verify/SKILL.md",
            manifest["extensions"]["com.openai"]["onboardingSkill"],
        )
        config = json.loads(
            (ROOT / ".plugins/plugin-manager/docs/documentation.json").read_text()
        )
        self.assertNotIn(
            "source_skill", config
        )  # the documentation reads every skill (R29)
        self.assertEqual(
            set(), set(config) - {"schema_version", "documentation", "marketplace_url"}
        )

    def test_former_actions_are_not_skills_of_their_own(self):
        # the marketplace creation belongs to setup, not to a skill or command of its own
        self.assertFalse((ROOT / "skills/marketplace-create").exists())
        # there is no skill that configures an association
        self.assertFalse((ROOT / "skills/configure").exists())

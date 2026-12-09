"""Public skill inventory and shared resources must survive host distribution."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from tests.support.plugin_fixture import materialize

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
NAMES = {"setup", "docs", "modify", "skill", "verify"}


class SkillEntrypointTests(unittest.TestCase):
    def check_inventory(self, root):
        entries = list((root / "skills").glob("*/SKILL.md"))
        self.assertEqual(NAMES, {p.parent.name for p in entries})
        for path in entries:
            text = path.read_text()
            self.assertEqual(path.parent.name, re.search(r"^name: (.+)$", text, re.M)[1])
            self.assertIn("../_shared/WORKFLOWS.md", text)
            self.assertIn(
                "../_shared/references/operator-language.md", text, path
            )  # every public skill loads the language rules (R9)
            for relative in re.findall(r"`(\.\./_shared/[^`]+)`", text):
                self.assertTrue((path.parent / relative.split(" ", 1)[0]).is_file(), relative)
        self.assertFalse((root / "skills/_shared/SKILL.md").exists())
        for relative in (
            "WORKFLOWS.md",
            "references/prerequisites.md",
            "scripts/workflows.py",
            "scripts/verify/__init__.py",
            "scripts/documentation.py",
            "templates/plugin/sync/Makefile",
            "templates/marketplace/sync/Makefile",
        ):
            self.assertTrue((root / "skills/_shared" / relative).is_file(), relative)

    def test_source_has_exactly_five_public_skills(self):
        self.check_inventory(ROOT)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(
            "./skills/verify/SKILL.md", manifest["extensions"]["com.openai"]["onboardingSkill"]
        )
        config = json.loads((ROOT / "docs/documentation.json").read_text())
        self.assertNotIn("source_skill", config)  # the documentation reads every skill (R29)
        self.assertEqual(
            set(), set(config) - {"schema_version", "documentation", "marketplace_url"}
        )

    def test_both_host_payloads_keep_shared_rules_and_five_skills(self):
        with tempfile.TemporaryDirectory() as directory:
            for host in ("claude", "codex"):
                with self.subTest(host=host):
                    self.check_inventory(materialize(Path(directory) / host, host))

    def test_claude_commands_route_to_public_skills_and_explicit_variants(self):
        for name in NAMES:
            self.assertIn(
                f"/skills/{name}/SKILL.md", (ROOT / "commands" / f"{name}.md").read_text()
            )
        self.assertFalse((ROOT / "commands/init.md").exists())
        # R20: the marketplace setup is a flow of setup, not a skill or command of its own
        self.assertFalse((ROOT / "skills/marketplace-create").exists())
        self.assertFalse((ROOT / "commands/marketplace-create.md").exists())
        # R21: the marketplace association of a plugin is the flow associate of setup, not a skill or command of its own
        self.assertFalse((ROOT / "skills/configure").exists())
        self.assertFalse((ROOT / "commands/configure.md").exists())
        self.assertTrue((ROOT / "skills/setup/flows/associate.md").is_file())

"""plugin_payload.py: what goes into the package of a plugin checkout. Fictional data only."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.support.marketplace_tools import plugin_payload
from tests.support.standard import SOURCE, STANDARD
from tests.support.workflow_fixture import WorkflowFixture

SKILL = "---\nname: setup\ndescription: Fictional.\n---\n# Setup\n"


class PayloadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "plugin.json").write_text(
            json.dumps({"name": "fictional", "description": "Fictional"})
        )

    def write(self, files):
        for relative, text in files.items():
            path = self.root / "skills" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def packages(self):
        _, portable, claude = plugin_payload.payload(self.root)
        return claude, plugin_payload.codex_payload(portable)

    def assert_packaged(self, expected, blocked):
        for files in self.packages():
            for relative, text in expected.items():
                self.assertEqual(files.get("skills/" + relative), text.encode(), relative)
            for relative in blocked:
                self.assertNotIn("skills/" + relative, files)

    def assert_refused(self, relative):
        path = self.root / "skills" / relative
        path.write_text("x")
        with self.assertRaisesRegex(ValueError, "DISTRIBUTION_ENTRY_FORBIDDEN"):
            plugin_payload.payload(self.root)
        path.unlink()

    def test_only_named_template_dot_files_are_packaged_and_private_files_are_refused(
        self,
    ):
        expected = {
            "example/templates/site/.gitignore.tpl": "dist/\n",
            "example/templates/site/public/.gitkeep": "",
            "example/templates/site/sync/.github/workflows/ci.yml": "x",
        }
        blocked = {
            "example/templates/site/sync/.github/other.yml": "x",
            "example/templates/site/.github/workflows/ci.yml": "x",
            "example/other/sync/.github/workflows/ci.yml": "x",
            "example/templates/site/.secret": "x",
            "example/templates/site/.hidden/inner.txt": "x",
            "example/templates/site/.gitignore": "x",
            "example/other/.gitignore.tpl": "x",
        }
        self.write({"example/SKILL.md": SKILL, **expected, **blocked})
        self.assert_packaged(expected, blocked)
        self.assert_refused("example/templates/site/.env.tpl")

    def test_the_plugins_folder_of_a_template_is_packaged_and_of_nothing_else(self):
        expected = {
            "setup/templates/seed/.plugins/fictional/index.json": "{}\n",
            "setup/templates/sync/.plugins/fictional/make.mk": "help:\n",
            "setup/templates/sync/.plugins/fictional/tools/check.py": "pass\n",
            "setup/templates/section/.plugins/fictional/Makefile": "help:\n",
            "setup/templates/marketplace/sync/.plugins/fictional/make.mk": "help:\n",
            "_shared/templates/seed/.plugins/fictional/notes.md": "# Notes\n",
            "_shared/templates/package/README.md": "# Fictional\n",
        }
        blocked = {
            "setup/templates/.plugins/fictional/no-kind.md": "x",
            "setup/templates/other/.plugins/fictional/other-kind.md": "x",
            "setup/templates/other/sync/.plugins/fictional/other-variant.md": "x",
            "setup/templates/marketplace/.plugins/fictional/no-kind.md": "x",
            "setup/templates/sync/nested/.plugins/fictional/too-deep.md": "x",
            "setup/other/sync/.plugins/fictional/outside-templates.md": "x",
            "setup/.plugins/fictional/outside-templates.md": "x",
            "setup/templates/sync/.plugins/fictional/.secret": "x",
            "setup/templates/sync/.plugins/fictional/.hidden/inner.md": "x",
            "setup/templates/sync/.plugins/fictional/__pycache__/check.pyc": "x",
        }
        self.write({"setup/SKILL.md": SKILL, **expected, **blocked})
        self.assert_packaged(expected, blocked)
        for private in (
            ".env",
            "server.key",
            "server.pem",
        ):  # refused inside the allowed folder too
            self.assert_refused("setup/templates/sync/.plugins/fictional/" + private)

    def test_a_plugin_without_a_skill_is_not_packaged(self):
        (self.root / "skills").mkdir()
        with self.assertRaisesRegex(ValueError, "PAYLOAD_SKILLS_MISSING"):
            plugin_payload.payload(self.root)


class CreatedPluginPayloadTests(WorkflowFixture, unittest.TestCase):
    """AC4: the standard that setup writes into a new plugin is in the package of that plugin."""

    def test_the_standard_of_a_new_plugin_is_in_both_packages(self):
        self.create()
        _, portable, claude = plugin_payload.payload(self.plugin)
        for files in (claude, plugin_payload.codex_payload(portable)):
            self.assertEqual(SOURCE.read_bytes(), files.get(STANDARD))
            self.assertIn("skills/fictional-skill/SKILL.md", files)


if __name__ == "__main__":
    unittest.main()

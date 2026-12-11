"""R35: the installation page reads the evidence of the running plugin only, and the marketplace address is recorded once,
for a plugin, for a new marketplace and for an existing settings file alike. Fictional repositories only."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import documentation as raw_documentation

from tests.support.delivery import (  # puts the shared scripts on the import path
    create,
    documentation,
    make_context,
)


def origin(folder, address):
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    subprocess.run(
        ["git", "-C", str(folder), "remote", "add", "origin", address], check=True
    )


class RunningPluginEvidence(unittest.TestCase):
    """installation_facts reads .plugins/<running plugin>/local.json and that of no other plugin."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repository"
        self.repo.mkdir()
        (self.repo / "plugin.json").write_text(json.dumps({"name": "demo"}))
        for name in ("market-a", "market-b"):
            (self.root / name).mkdir()
            (self.root / name / "marketplace.json").write_text(
                json.dumps({"name": name, "plugins": []})
            )
            origin(self.root / name, "https://github.com/example/" + name + ".git")

    def evidence(self, plugin, market):
        folder = self.repo / ".plugins" / plugin
        folder.mkdir(parents=True)
        (folder / "local.json").write_text(
            json.dumps({"schema_version": 1, "marketplace_path": "../" + market})
        )

    def test_the_evidence_of_the_running_plugin_decides_not_that_of_another_one(self):
        self.evidence("plugin-manager", "market-a")
        self.evidence(
            "zeta-plugin", "market-b"
        )  # sorts after the running plugin: the old search let the last folder win
        found = documentation.installation_facts(self.repo)
        self.assertEqual(
            ("market-a", "https://github.com/example/market-a", "demo@market-a"),
            (found["market"], found["url"], found["id"]),
        )
        other = raw_documentation.installation_facts(
            self.repo, ctx=make_context(plugin="zeta-plugin")
        )
        self.assertEqual(
            ("market-b", "https://github.com/example/market-b"),
            (other["market"], other["url"]),
        )

    def test_evidence_of_other_plugins_alone_leaves_every_fact_open(self):
        self.evidence("zeta-plugin", "market-b")
        found = documentation.installation_facts(self.repo)
        self.assertEqual(
            (None, None, None), (found["market"], found["url"], found["id"])
        )


class MarketplaceAddressIsRecorded(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.market = self.root / "market"
        self.market.mkdir()
        origin(self.market, "git@github.com:example/market.git")

    def manifest(self):
        return json.loads(
            (
                self.market / ".plugins/plugin-manager/docs/documentation.json"
            ).read_text()
        )

    def document(self):
        """A marketplace as `setup` creates it, then its documentation."""
        if not (self.market / "marketplace.json").exists():
            create.new_marketplace(
                self.market,
                name="fictional-market",
                display_name="Fictional Market",
                owner="Fictional Publisher",
            )
        chosen = (
            self.market / ".plugins/plugin-manager/docs/documentation.json"
        ).exists()
        documentation.run(
            self.market, self.market, languages=None if chosen else ["de", "en"]
        )

    def test_a_new_marketplace_records_its_own_origin(self):
        self.document()
        self.assertEqual(
            "https://github.com/example/market", self.manifest()["marketplace_url"]
        )
        self.assertIn(
            "https://github.com/example/market",
            (
                self.market / ".plugins/plugin-manager/docs/en/installation.md"
            ).read_text(),
        )

    def test_an_existing_settings_file_without_the_address_gets_it_once_and_keeps_the_rest(
        self,
    ):
        (self.market / ".plugins/plugin-manager/docs").mkdir(parents=True)
        settings = {
            "schema_version": 1,
            "documentation": {"languages": ["en"], "default_language": "en"},
        }
        (self.market / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(settings)
        )
        self.document()
        self.assertEqual(
            dict(settings, marketplace_url="https://github.com/example/market"),
            self.manifest(),
        )
        before = (
            self.market / ".plugins/plugin-manager/docs/documentation.json"
        ).read_bytes()
        self.document()
        self.assertEqual(
            before,
            (
                self.market / ".plugins/plugin-manager/docs/documentation.json"
            ).read_bytes(),
        )

    def test_the_start_pages_of_a_new_marketplace_follow_existing_monolingual_settings(
        self,
    ):  # R54
        (self.market / ".plugins/plugin-manager/docs").mkdir(parents=True)
        settings = {
            "schema_version": 1,
            "documentation": {"languages": ["en"], "default_language": "en"},
        }
        (self.market / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(settings)
        )
        self.document()
        page = (self.market / "README.md").read_text()
        self.assertIn(".plugins/plugin-manager/docs/en/installation.md", page)
        self.assertNotIn(".plugins/plugin-manager/docs/de/", page)
        self.assertNotIn("README.en.md", page)
        self.assertNotIn("Deutsch", page)
        self.assertFalse((self.market / "README.en.md").exists())
        self.assertTrue(
            (self.market / ".plugins/plugin-manager/docs/en/installation.md").is_file()
        )

    def test_an_existing_address_is_never_replaced(self):
        (self.market / ".plugins/plugin-manager/docs").mkdir(parents=True)
        settings = {
            "schema_version": 1,
            "marketplace_url": "https://github.com/other/place",
            "documentation": {"languages": ["en"], "default_language": "en"},
        }
        (self.market / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(settings)
        )
        self.document()
        self.assertEqual(
            "https://github.com/other/place", self.manifest()["marketplace_url"]
        )

    def test_the_documentation_run_adds_the_address_to_an_existing_manifest_without_it(
        self,
    ):
        self.document()
        path = self.market / ".plugins/plugin-manager/docs/documentation.json"
        data = self.manifest()
        del data["marketplace_url"]
        path.write_text(json.dumps(data))
        documentation.run(self.market, self.market)
        self.assertEqual(
            "https://github.com/example/market", self.manifest()["marketplace_url"]
        )

    def test_the_documentation_answer_speaks_the_language_asked(self):
        self.document()
        german = documentation.run(self.market, self.market, message_language="de")[
            "next"
        ]
        english = documentation.run(self.market, self.market, message_language="en")[
            "next"
        ]
        self.assertTrue(german.startswith("Die result_message ist die ganze Antwort"))
        self.assertTrue(english.startswith("The result_message is the whole answer"))
        for text in (german, english):  # R53: the answer names no second command
            self.assertNotIn("validate", text)


if __name__ == "__main__":
    unittest.main()

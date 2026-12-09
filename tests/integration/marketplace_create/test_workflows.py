"""End-to-end creation/configuration using fictional repositories and isolated hosts."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support.bound import SCRIPTS, SETUP_SCRIPTS
from tests.support.delivery import workflows as flow
from tests.support.workflow_fixture import WorkflowFixture

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


class MarketplaceCreateWorkflowTests(WorkflowFixture, unittest.TestCase):
    def test_sync_then_repeated_create_remains_idempotent(self):
        (self.market / ".claude-plugin/marketplace.json").write_text("{}")
        subprocess.run(
            [sys.executable, "-B", "scripts/marketplace.py", "sync"],
            cwd=self.market,
            check=True,
            capture_output=True,
        )
        config = json.loads((self.market / "marketplace.json").read_text())
        result = flow.create_marketplace(
            self.market, config["name"], config["displayName"], config["owner"]["name"]
        )
        self.assertEqual(result["changed"], [])

    def test_no_embedded_new_plugins_or_automatic_init(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            flow.create_plugin(
                self.market / "plugins/new", self.market, skeleton=True, license="deferred"
            )
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "workflows.py"), "init"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "plugin.json").exists())
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "plugin_audit.py"),
                "init",
                "--source",
                str(self.source),
                "--output",
                str(self.root / "never-created"),
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "never-created").exists())


class MarketplaceFlowAcceptanceTests(unittest.TestCase):
    """R20: marketplace setup inside the central entry, with the real helper and generator."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.market = self.root / "catalog"
        self.market.mkdir()
        subprocess.run(["git", "init", "-q", str(self.market)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(self.market),
                "remote",
                "add",
                "origin",
                "https://github.com/example/catalog.git",
            ],
            check=True,
        )
        self.helper = SETUP_SCRIPTS / "setup_state.py"

    def call(self, operation, *args):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-I",
                str(self.helper),
                operation,
                "--target",
                str(self.market),
                *args,
            ],
            capture_output=True,
            text=True,
            env={"PATH": ""},
        )
        return result.returncode, json.loads(result.stdout)

    def create(self):
        return flow.create_marketplace(
            self.market, "fictional-market", "Fictional Market", "Fictional Publisher"
        )

    def test_end_to_end_language_create_record_skeleton_ready(self):
        self.assertEqual("language", self.call("status")[1]["next"])
        self.assertEqual(0, self.call("language", "--language", "de")[0])
        self.assertEqual("configure", self.call("status")[1]["next"])
        self.assertFalse((self.market / "marketplace.json").exists())
        result = self.create()
        self.assertEqual((False, "create-marketplace"), (result["published"], result["action"]))
        self.assertNotIn("ok", result)
        self.assertEqual(
            "configure", self.call("status")[1]["next"]
        )  # a created product is no evidence
        code, recorded = self.call(
            "record", "--kind", "marketplace", "--artifact", "fictional-market"
        )
        self.assertEqual((0, True), (code, recorded["ok"]))
        status = self.call("status")[1]
        self.assertEqual(
            ("skeleton", "marketplace", True),
            (status["next"], status["state"], status["plugin_configured"]),
        )
        code, setup = self.call("setup")
        self.assertEqual((0, True), (code, setup["ok"]))
        status = self.call("status")[1]
        self.assertEqual(("ready", True), (status["next"], status["matches_template"]))

    def test_saving_the_language_secures_the_exact_ignore_rules_of_a_marketplace_and_keeps_the_rest(
        self,
    ):  # R11
        (self.market / ".gitignore").write_text("build/\n")
        code, answer = self.call("language", "--language", "de")
        self.assertEqual((0, True), (code, answer["ok"]))
        self.assertEqual(
            "build/\n/.project/operator.json\n", (self.market / ".gitignore").read_text()
        )
        self.assertEqual(0, self.call("language", "--language", "de")[0])
        self.assertEqual(
            "build/\n/.project/operator.json\n", (self.market / ".gitignore").read_text()
        )

    def test_a_differing_seed_file_is_never_changed_and_the_creation_stops_before_any_write(
        self,
    ):  # R20
        (self.market / "CUSTOM.AGENTS.md").write_text("Own instructions of the person.\n")
        with self.assertRaises(ValueError) as caught:
            self.create()
        self.assertEqual("existing_differs", caught.exception.code)
        self.assertEqual(
            "Own instructions of the person.\n", (self.market / "CUSTOM.AGENTS.md").read_text()
        )
        self.assertEqual(
            ["CUSTOM.AGENTS.md"],
            sorted(path.name for path in self.market.iterdir() if path.name != ".git"),
        )

    def other_market(self):
        other = self.root / "other-market"
        other.mkdir()
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(other),
                "remote",
                "add",
                "origin",
                "https://github.com/example/other-market.git",
            ],
            check=True,
        )
        return other

    def test_a_marketplace_json_with_other_bytes_is_never_changed_and_the_creation_stops_before_any_write(
        self,
    ):  # R20
        other = self.other_market()
        content = json.dumps(
            {
                "name": "other-market",
                "displayName": "Other Market",
                "owner": {"name": "Fictional Publisher"},
                "plugins": [],
            },
            indent=1,
        )
        (other / "marketplace.json").write_text(content)
        with self.assertRaises(ValueError) as caught:
            flow.create_marketplace(other, "other-market", "Other Market", "Fictional Publisher")
        self.assertEqual("existing_differs", caught.exception.code)
        self.assertEqual(content, (other / "marketplace.json").read_text())
        self.assertEqual(
            ["marketplace.json"],
            sorted(path.name for path in other.iterdir() if path.name != ".git"),
        )

    def test_a_host_catalog_with_other_bytes_is_never_changed_and_the_creation_stops_before_any_write(
        self,
    ):  # R20
        other = self.other_market()
        (other / ".claude-plugin").mkdir()
        (other / ".claude-plugin/marketplace.json").write_text("{}")
        with self.assertRaises(ValueError) as caught:
            flow.create_marketplace(other, "other-market", "Other Market", "Fictional Publisher")
        self.assertEqual("existing_differs", caught.exception.code)
        self.assertEqual("{}", (other / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(
            [".claude-plugin"], sorted(path.name for path in other.iterdir() if path.name != ".git")
        )

    def test_existing_start_pages_and_generated_pages_are_kept_and_only_the_missing_ones_are_added(
        self,
    ):  # R54
        (self.market / "docs/de").mkdir(parents=True)
        (self.market / "README.md").write_text("Own start page of the person.\n")
        (self.market / "docs/de/installation.md").write_text("Own installation page.\n")
        self.create()
        self.assertEqual("Own start page of the person.\n", (self.market / "README.md").read_text())
        self.assertEqual(
            "Own installation page.\n", (self.market / "docs/de/installation.md").read_text()
        )
        self.assertTrue(
            (self.market / "README.en.md").is_file()
        )  # the missing start page of the other language is added
        self.assertTrue((self.market / "docs/en/installation.md").is_file())
        self.assertTrue((self.market / "docs/documentation.json").is_file())

    def test_repetition_is_idempotent_and_identity_conflict_stops(self):
        self.create()
        self.assertEqual([], self.create()["changed"])
        before = (self.market / "marketplace.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "identity conflicts"):
            flow.create_marketplace(
                self.market, "other-market", "Fictional Market", "Fictional Publisher"
            )
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())

    def test_missing_or_invalid_facts_stop_before_any_write_and_the_git_author_is_never_the_owner(
        self,
    ):  # R20
        subprocess.run(
            ["git", "-C", str(self.market), "config", "user.name", "Fictional Git Author"],
            check=True,
        )
        for arguments, text in (
            (("fictional-market", "Fictional Market", None), "owner is required"),
            (("Not Kebab", "Fictional Market", "Fictional Publisher"), "lowercase kebab-case"),
            ((None, "Fictional Market", "Fictional Publisher"), "lowercase kebab-case"),
            (("fictional-market", "  ", "Fictional Publisher"), "Display name is required"),
        ):
            with self.subTest(arguments=arguments):
                with self.assertRaisesRegex(ValueError, text):
                    flow.create_marketplace(self.market, *arguments)
                self.assertEqual(
                    [], [path.name for path in self.market.iterdir() if path.name != ".git"]
                )

    def test_an_existing_marketplace_json_supplies_the_missing_values(self):  # R20
        existing = {
            "name": "fictional-market",
            "displayName": "Fictional Market",
            "owner": {"name": "Fictional Publisher"},
            "plugins": [],
        }
        (self.market / "marketplace.json").write_bytes(flow.encode(existing))
        flow.create_marketplace(self.market)
        self.assertEqual(existing, json.loads((self.market / "marketplace.json").read_text()))

    def test_an_incomplete_existing_marketplace_json_is_refused_with_a_code_and_nothing_is_written(
        self,
    ):  # R1, R20
        for content in (
            {"name": "fictional-market", "owner": "Fictional Publisher"},
            {"name": "fictional-market", "displayName": "Fictional Market", "owner": {"name": "x"}},
        ):
            with self.subTest(content=content):
                (self.market / "marketplace.json").write_text(json.dumps(content))
                with self.assertRaises(ValueError) as caught:
                    flow.create_marketplace(
                        self.market, "fictional-market", "Fictional Market", "Fictional Publisher"
                    )
                self.assertEqual("unsupported_format", caught.exception.code)
                self.assertEqual(
                    content, json.loads((self.market / "marketplace.json").read_text())
                )
                self.assertEqual(
                    ["marketplace.json"],
                    sorted(path.name for path in self.market.iterdir() if path.name != ".git"),
                )

    def test_plugin_repository_is_no_marketplace(self):
        (self.market / "plugin.json").write_text('{"name": "demo-plugin"}')
        with self.assertRaisesRegex(ValueError, "plugin repository"):
            self.create()
        self.assertFalse((self.market / "marketplace.json").exists())

    def test_deviating_synced_file_neither_blocks_nor_changes_and_becomes_a_sync_decision(self):
        (self.market / "scripts").mkdir()
        mine = b"# my own verify\n"
        (self.market / "scripts/verify").mkdir(parents=True, exist_ok=True)
        (self.market / "scripts/verify/structure.py").write_bytes(mine)
        self.create()
        self.assertEqual(mine, (self.market / "scripts/verify/structure.py").read_bytes())
        self.assertTrue(
            (self.market / "scripts/marketplace.py").is_file()
        )  # missing synced files are created
        self.assertEqual(0, self.call("language", "--language", "de")[0])
        self.assertEqual(
            0, self.call("record", "--kind", "marketplace", "--artifact", "fictional-market")[0]
        )
        self.assertEqual("skeleton", self.call("status")[1]["next"])
        self.assertEqual(0, self.call("setup")[0])
        status = self.call("status")[1]
        self.assertEqual("sync", status["next"])
        self.assertEqual(
            ["scripts/verify/structure.py"], [d["path"] for d in status["sync"]["decisions"]]
        )

    def test_a_new_marketplace_has_its_pages_so_the_start_page_has_no_dead_link(self):  # R54
        self.create()
        for language in ("de", "en"):
            for page in ("installation.md", "concepts.md", "development.md"):
                self.assertTrue((self.market / "docs" / language / page).is_file(), page)
            self.assertNotIn(
                "{{",
                (self.market / "docs" / language / "installation.md").read_text(encoding="utf-8"),
            )
        self.assertTrue((self.market / "docs/style.md").is_file())  # R38: the style page is seeded
        sys.path.insert(0, str(ROOT / "skills/_shared/scripts"))
        from tests.support.delivery import documentation

        self.assertEqual([], documentation.validate(self.market))

    def test_starter_readmes_have_the_expected_structure(self):
        self.create()
        for name in ("README.md", "README.en.md"):
            text = (self.market / name).read_text(encoding="utf-8")
            for gone in (
                "make verify",
                "make check-marketplace",
                "make sync-marketplace",
                "update-local",
                "plugin-verify",
                "marketplace-verify",
            ):
                self.assertNotIn(gone, text, name)
            self.assertIn(
                "## 📦 Plugins", text, name
            )  # R54: a start page for people; commands are on the development page
            self.assertNotIn("{{", text, name)
        self.assertTrue((self.market / "assets/icon.png").is_file())

"""R15, R21, R22, R24: the name of the running plugin comes from the context, and the sentences of the generators and of modify
come from the message files in the language of the person. Fictional repositories only."""

import json
import unittest

from tests.support.bound import Bound
from tests.support.delivery import make_context
from tests.support.workflow_fixture import ROOT, WorkflowFixture, flow

RUNNER = "fictional-runner"
MODIFY = ROOT / "skills/modify/scripts/modify.py"
CONFIG = ".project/plugins/" + RUNNER + "/config.json"
LOCAL = ".project/plugins/" + RUNNER + "/local.json"


class RunningPluginName(WorkflowFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.other = make_context(plugin=RUNNER)
        self.created = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            description="Fictional acceptance capability",
            author="Fictional Publisher",
            languages=["de", "en"],
            default_language="de",
            license="deferred",
            message_language="de",
            ctx=self.other,
        )
        helper = flow.state_helper()
        result = helper.record(
            helper.Context(self.other, RUNNER), str(self.plugin), "plugin", "new-plugin"
        )
        self.assertTrue(result["ok"], result)

    def test_creation_writes_the_association_under_the_running_plugin_only(self):
        self.assertEqual(
            ["local.json"],
            [p.name for p in (self.plugin / ".project/plugins").glob("*/local.json")],
        )
        self.assertTrue((self.plugin / LOCAL).is_file())
        self.assertFalse((self.plugin / ".project/plugins/plugin-manager").exists())
        self.assertIn(
            "/" + RUNNER + ":verify (in Codex: $" + RUNNER + ":verify)", self.created["next"]
        )
        self.assertTrue(self.created["next"].startswith("Bestätige SCOPE.md"))

    def test_associate_changes_the_evidence_of_the_running_plugin_and_answers_in_the_language_asked(
        self,
    ):
        second = self.repo("second-market")
        flow.create_marketplace(second, "second-market", "Second Market", "Fictional Publisher")
        german = flow.associate(
            self.plugin, second, plan=False, message_language="de", ctx=self.other
        )
        self.assertEqual(
            "second-market", json.loads((self.plugin / CONFIG).read_text())["marketplace"]["name"]
        )
        self.assertTrue(german["next"].startswith("Geänderte versionierte Dateien"))
        self.assertIn("Es wurde nichts eingecheckt", german["next"])
        english = flow.associate(self.plugin, self.market, message_language="en", ctx=self.other)
        self.assertEqual(
            "fictional-market",
            json.loads((self.plugin / CONFIG).read_text())["marketplace"]["name"],
        )
        self.assertTrue(english["next"].startswith("Committed files changed"))

    def test_modify_names_the_running_plugin_in_its_notes_in_both_languages(self):
        modify = Bound(flow.module(MODIFY, "modify_running_plugin"), self.other)
        german = modify.modify(self.plugin, name="renamed-plugin", message_language="de")
        self.assertEqual(
            "renamed-plugin", json.loads((self.plugin / "plugin.json").read_text())["name"]
        )
        self.assertTrue(
            any(
                "/" + RUNNER + ":docs (in Codex: $" + RUNNER + ":docs)" in note
                for note in german["follow_up"]
            )
        )
        self.assertTrue(any("wurde nichts eingecheckt" in note for note in german["follow_up"]))
        english = modify.modify(
            self.plugin, description="Another fictional capability", message_language="en"
        )
        self.assertTrue(any("Nothing was committed" in note for note in english["follow_up"]))

    def test_modify_without_the_marketplace_says_what_remains_in_the_language_asked(self):
        modify = Bound(flow.module(MODIFY, "modify_running_plugin_away"), self.other)
        (self.plugin / LOCAL).unlink()
        result = modify.modify(
            self.plugin, description="Changed while the marketplace is away", message_language="de"
        )
        self.assertTrue(result["catalog_entry_remains"])
        self.assertTrue(
            result["follow_up"][0].startswith("Der Marketplace-Ordner ist nicht verfügbar")
        )


class CreationChecksTexts(WorkflowFixture, unittest.TestCase):
    def test_an_unassessed_licensing_check_is_worded_in_the_language_asked(self):
        flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            description="Fictional acceptance capability",
            author="Fictional Publisher",
            languages=["en"],
            default_language="en",
            license="deferred",
        )
        self.assertTrue(
            flow.creation_checks(self.plugin, self.market, None, "de")["licensing"].startswith(
                "nicht bewertet"
            )
        )
        self.assertTrue(
            flow.creation_checks(self.plugin, self.market, None, "en")["licensing"].startswith(
                "not_assessed"
            )
        )


if __name__ == "__main__":
    unittest.main()

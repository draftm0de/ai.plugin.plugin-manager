"""R24: modify changes what a plugin or marketplace states about itself; fictional repositories only."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support.bound import Bound
from tests.support.delivery import said
from tests.support.workflow_fixture import ROOT, WorkflowFixture, flow

MODIFY = ROOT / "skills/modify/scripts/modify.py"
CONFIG = ".project/plugins/plugin-manager/config.json"
LOCAL = ".project/plugins/plugin-manager/local.json"


def load_modify():
    return Bound(flow.module(MODIFY, "modify_under_test"), flow.ctx)


def snapshot(*roots):
    return {
        str(p): p.read_bytes()
        for base in roots
        for p in sorted(base.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(base).parts
    }


def data(path):
    return json.loads(Path(path).read_text())


class ModifyBase(WorkflowFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.modify = load_modify()
        self.create_configured()

    def entry(self, name="new-plugin"):
        return next(
            e for e in data(self.market / "marketplace.json")["plugins"] if e.get("name") == name
        )

    def record_market(self):
        helper = flow.state_helper()
        result = helper.record(
            helper.Context(flow.ctx, "plugin-manager"),
            str(self.market),
            "marketplace",
            "fictional-market",
        )
        self.assertTrue(result["ok"], result)


class PluginModifyTests(ModifyBase):
    def test_description_and_display_name_follow_into_the_manifests_and_the_marketplace_entry(self):
        result = self.modify.modify(
            self.plugin, display_name="Changed Plugin", description="A changed fictional capability"
        )
        self.assertEqual(
            ("modify", "plugin", False, False),
            (
                result["action"],
                result["kind"],
                result["published"],
                result["catalog_entry_remains"],
            ),
        )
        manifest = data(self.plugin / "plugin.json")
        self.assertEqual("A changed fictional capability", manifest["description"])
        self.assertEqual(
            "Changed Plugin", manifest["extensions"]["com.openai"]["interface"]["displayName"]
        )
        self.assertEqual("new-plugin", manifest["name"])
        self.assertEqual(
            {"displayName": "Changed Plugin", "description": "A changed fictional capability"},
            {k: self.entry()[k] for k in ("displayName", "description")},
        )
        self.assertEqual(
            "A changed fictional capability",
            data(self.plugin / ".claude-plugin/plugin.json")["description"],
        )
        flow.module(
            ROOT / "skills/_shared/scripts/verify/__init__.py", "trusted_verify"
        ).marketplace(self.market)  # catalogs still valid
        self.assertTrue(result["changed"])

    def test_rename_follows_name_artifact_entry_and_local_mapping_but_keeps_the_repository(self):
        repository = self.entry()["repository"]
        result = self.modify.modify(self.plugin, name="renamed-plugin")
        self.assertEqual(
            ("renamed-plugin", "renamed-plugin"),
            (data(self.plugin / "plugin.json")["name"], data(self.plugin / CONFIG)["artifact"]),
        )
        self.assertEqual("renamed-plugin", data(self.plugin / ".claude-plugin/plugin.json")["name"])
        names = [e.get("name") for e in data(self.market / "marketplace.json")["plugins"]]
        self.assertIn("renamed-plugin", names)
        self.assertNotIn("new-plugin", names)
        self.assertEqual(repository, self.entry("renamed-plugin")["repository"])
        sources = data(self.market / ".local/marketplace.json")["sources"]
        self.assertEqual(["renamed-plugin"], list(sources))
        self.assertEqual(os.path.relpath(self.plugin, self.market), sources["renamed-plugin"])
        self.assertEqual("new-plugin", result["from"]["name"])
        self.assertEqual("renamed-plugin", result["to"]["name"])
        self.assertTrue(any("/plugin-manager:docs" in note for note in result["follow_up"]))

    def test_the_dry_run_asks_with_every_file_and_the_run_lists_what_it_wrote(self):  # R55
        asked = self.modify.modify(
            self.plugin, display_name="Renamed Fixture", dry_run=True, message_language="de"
        )
        done = self.modify.modify(
            self.plugin, display_name="Renamed Fixture", message_language="de"
        )
        self.assertTrue(asked["write_request"].endswith("Darf ich schreiben?"))
        self.assertTrue(done["changed"])
        for path in done["changed"]:
            relative = os.path.relpath(path, self.plugin)
            self.assertIn("* %s (ändern)" % relative, asked["write_request"])
            self.assertIn("- " + relative, done["result_message"])

    def test_a_dry_run_lists_the_consequences_and_writes_nothing(self):
        before = snapshot(self.plugin, self.market)
        result = self.modify.modify(self.plugin, name="renamed-plugin", dry_run=True)
        self.assertEqual((True, []), (result["dry_run"], result["changed"]))
        names = {Path(path).name for path in result["would_change"]}
        self.assertTrue({"plugin.json", "config.json", "marketplace.json"} <= names, names)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_same_values_change_nothing(self):
        before = snapshot(self.plugin, self.market)
        result = self.modify.modify(
            self.plugin,
            description="Fictional acceptance capability",
            display_name="Fictional Plugin",
        )
        self.assertEqual(([], False), (result["changed"], result["catalog_entry_remains"]))
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_dry_run_with_unchanged_values_asks_for_nothing_and_writes_nothing(self):  # R24
        before = snapshot(self.plugin, self.market)
        result = self.modify.modify(
            self.plugin, description="Fictional acceptance capability", dry_run=True
        )
        self.assertEqual(([], []), (result["changed"], result["would_change"]))
        self.assertIsNone(result["write_request"])
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_failing_second_write_of_a_rename_leaves_both_repositories_unchanged(self):  # R24
        before = snapshot(self.plugin, self.market)
        real, calls = os.replace, {"n": 0}

        def failing(source, destination):
            calls["n"] += 1
            if calls["n"] == 2:
                raise OSError("forced failure")
            return real(source, destination)

        with patch.object(flow.os, "replace", side_effect=failing), self.assertRaises(OSError):
            self.modify.modify(self.plugin, name="renamed-plugin")
        self.assertGreaterEqual(calls["n"], 2)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_unavailable_marketplace_reports_the_remaining_catalog_entry_and_leaves_it_alone(self):
        (self.plugin / LOCAL).unlink()
        market_before = snapshot(self.market)
        result = self.modify.modify(
            self.plugin, description="Changed while the marketplace is away"
        )
        self.assertTrue(result["catalog_entry_remains"])
        self.assertIn(
            "change the catalog entry of the plugin there (name, display name, description)",
            result["follow_up"][0],
        )  # R24: names the values to change
        self.assertEqual(
            "Changed while the marketplace is away",
            data(self.plugin / "plugin.json")["description"],
        )
        self.assertEqual(market_before, snapshot(self.market))

    def test_invalid_values_and_conflicts_are_refused_before_any_write(self):
        taken = data(self.market / "marketplace.json")
        taken["plugins"].append(
            {
                "name": "taken-name",
                "displayName": "Taken",
                "description": "Another plugin",
                "repository": "https://github.com/example/another.git",
            }
        )
        (self.market / "marketplace.json").write_text(json.dumps(taken, indent=2) + "\n")
        before = snapshot(self.plugin, self.market)
        for values in (
            {"name": "Not Kebab"},
            {"name": ""},
            {"display_name": "  "},
            {"description": ""},
            {"name": "taken-name"},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.modify.modify(self.plugin, **values)
            self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_name_listed_for_another_repository_is_refused_with_the_code_name_taken_and_its_message(
        self,
    ):  # R24
        taken = data(self.market / "marketplace.json")
        taken["plugins"].append(
            {
                "name": "taken-name",
                "displayName": "Taken",
                "description": "Another plugin",
                "repository": "https://github.com/example/another.git",
            }
        )
        (self.market / "marketplace.json").write_text(json.dumps(taken, indent=2) + "\n")
        subprocess.run(
            [sys.executable, "-B", "scripts/marketplace.py", "sync"],
            cwd=self.market,
            check=True,
            capture_output=True,
        )  # catalogs follow the entry
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            self.modify.modify(self.plugin, name="taken-name")
        self.assertEqual(
            ("name_taken", "taken-name"), (caught.exception.code, caught.exception.facts["name"])
        )
        self.assertEqual(before, snapshot(self.plugin, self.market))
        self.assertIn(
            "because the name taken-name is already listed in the marketplace for another repository",
            said(caught.exception, "en"),
        )
        self.assertIn("Please choose another name", said(caught.exception, "en"))

    def test_a_structure_check_failure_without_a_code_becomes_structure_invalid_and_a_coded_one_stays(
        self,
    ):  # R24
        def uncoded():
            raise ValueError("unforeseen")

        with self.assertRaises(ValueError) as caught:
            self.modify.structure_checked(uncoded, self.plugin)
        self.assertEqual(
            ("structure_invalid", str(self.plugin)),
            (caught.exception.code, str(caught.exception.facts["path"])),
        )
        self.assertIn(
            "because the files of the repository %s are not in the state the checks expect."
            % self.plugin,
            said(caught.exception, "en"),
        )
        self.assertIn(
            "Bitte rufe /plugin-manager:verify (in Codex: $plugin-manager:verify) für diesen Ordner auf",
            said(caught.exception, "de"),
        )

    def test_a_repository_that_fails_its_structure_check_is_refused_with_the_code_of_that_failure_and_its_message(
        self,
    ):  # R24
        config = data(self.market / "marketplace.json")
        config["plugins"].append(
            {
                "name": "unlisted",
                "displayName": "Unlisted",
                "description": "Not in the catalogs",
                "repository": "https://github.com/example/unlisted.git",
            }
        )
        (self.market / "marketplace.json").write_text(
            json.dumps(config, indent=2) + "\n"
        )  # the catalogs are not regenerated
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            self.modify.modify(self.plugin, description="Changed")
        self.assertEqual("CATALOG_STALE", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))
        self.assertIn(
            "because the catalogs of the marketplace are missing or out of date",
            said(caught.exception, "en"),
        )
        self.assertNotIn("drift", said(caught.exception, "en"))
        self.assertIn(
            "Bitte erzeuge sie neu, indem du in einem Terminal im Repository-Ordner diesen Befehl ausführst",
            said(caught.exception, "de"),
        )

    def never_set_up(self):
        """The plugin as one that `setup` never configured: no .project folder and no managed standards."""
        shutil.rmtree(self.plugin / ".project")
        shutil.rmtree(self.plugin / "docs/standards")

    def test_a_plugin_that_was_never_set_up_is_changed_and_gets_no_setup_state(self):  # R24
        self.never_set_up()
        market_before = snapshot(self.market)
        result = self.modify.modify(self.plugin, description="Changed without a setup")
        self.assertEqual(
            "Changed without a setup", data(self.plugin / "plugin.json")["description"]
        )
        self.assertTrue(result["catalog_entry_remains"])
        self.assertFalse((self.plugin / ".project").exists())
        self.assertEqual(market_before, snapshot(self.market))

    def test_the_given_marketplace_that_plugin_json_names_gets_the_new_entry(self):  # R24
        self.never_set_up()
        self.name_marketplace("fictional-market")
        result = self.modify.modify(
            self.plugin, description="Listed again", marketplace=self.market
        )
        self.assertFalse(result["catalog_entry_remains"])
        self.assertEqual("Listed again", self.entry()["description"])

    def test_a_given_folder_with_another_marketplace_is_refused_before_any_write(self):  # R24
        self.never_set_up()
        self.name_marketplace("another-market")
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            self.modify.modify(self.plugin, description="x", marketplace=self.market)
        self.assertEqual("checkout_differs", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def name_marketplace(self, name):
        path = self.plugin / "plugin.json"
        manifest = data(path)
        manifest.setdefault("extensions", {})["io.draftmode.marketplace"] = {"name": name}
        path.write_text(json.dumps(manifest, indent=2) + "\n")

    def test_a_folder_that_is_no_repository_of_either_kind_is_refused(self):
        other = self.repo("other-plugin")
        with self.assertRaises(ValueError) as caught:
            self.modify.modify(other, description="Nothing here")
        self.assertEqual("no_plugin_repository", caught.exception.code)


class MarketplaceModifyTests(ModifyBase):
    def test_rename_changes_the_catalogs_and_evidence_and_lists_but_never_touches_the_plugins(self):
        self.record_market()
        plugin_before = snapshot(self.plugin)
        result = self.modify.modify(
            self.market, name="renamed-market", display_name="Renamed Market"
        )
        self.assertEqual(
            ("modify", "marketplace", False),
            (result["action"], result["kind"], result["published"]),
        )
        config = data(self.market / "marketplace.json")
        self.assertEqual(
            ("renamed-market", "Renamed Market"), (config["name"], config["displayName"])
        )
        self.assertEqual(
            "renamed-market", data(self.market / ".claude-plugin/marketplace.json")["name"]
        )
        self.assertEqual("renamed-market", data(self.market / CONFIG)["artifact"])
        self.assertEqual(
            [{"name": "new-plugin", "path": os.path.relpath(self.plugin, self.market)}],
            result["affected_plugins"],
        )
        self.assertEqual(plugin_before, snapshot(self.plugin))

    def test_a_change_of_the_display_name_alone_lists_no_affected_plugins(self):  # R24
        self.record_market()
        plugin_before = snapshot(self.plugin)
        result = self.modify.modify(self.market, display_name="Renamed Market")
        self.assertEqual("Renamed Market", data(self.market / "marketplace.json")["displayName"])
        self.assertEqual([], result["affected_plugins"])
        self.assertEqual(plugin_before, snapshot(self.plugin))

    def test_a_marketplace_dry_run_asks_with_the_files_and_writes_nothing(self):  # R24, R55
        self.record_market()
        before = snapshot(self.plugin, self.market)
        result = self.modify.modify(
            self.market, name="renamed-market", dry_run=True, message_language="en"
        )
        self.assertEqual((True, []), (result["dry_run"], result["changed"]))
        request = result["write_request"]
        for relative in ("marketplace.json", ".claude-plugin/marketplace.json", CONFIG):
            self.assertIn("* %s (change)" % relative, request)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_same_marketplace_values_change_nothing_and_ask_for_nothing(self):  # R24
        self.record_market()
        before = snapshot(self.plugin, self.market)
        config = data(self.market / "marketplace.json")
        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run):
                result = self.modify.modify(
                    self.market,
                    name=config["name"],
                    display_name=config["displayName"],
                    dry_run=dry_run,
                )
                self.assertEqual(([], []), (result["changed"], result["would_change"]))
                self.assertIsNone(result.get("write_request"))
                self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_description_is_not_a_marketplace_field(self):
        self.record_market()
        before = snapshot(self.market)
        with self.assertRaises(ValueError):
            self.modify.modify(self.market, description="Marketplaces have none")
        self.assertEqual(before, snapshot(self.market))

    def test_a_plugin_takes_the_new_marketplace_name_through_associate_without_catalog_changes(
        self,
    ):
        self.record_market()
        self.modify.modify(self.market, name="renamed-market")
        before_market = snapshot(self.market)
        result = flow.associate(self.plugin, self.market)
        self.assertEqual("renamed-market", data(self.plugin / CONFIG)["marketplace"]["name"])
        self.assertEqual(
            before_market, snapshot(self.market)
        )  # identity update only: no entry, no catalog
        self.assertFalse(result["old_catalog_entry_remains"])
        self.assertTrue(any(path.endswith("config.json") for path in result["changed"]))


class ModifyCommandLineTests(ModifyBase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-I", str(MODIFY), *args],
            capture_output=True,
            text=True,
            env={"PATH": os.environ["PATH"]},
        )  # git is a documented prerequisite

    def test_success_prints_the_answer_and_exits_zero(self):
        result = self.run_cli(
            "--root", str(self.plugin), "--description", "Changed through the command line"
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        answer = json.loads(result.stdout)
        self.assertEqual(
            ("modify", "plugin", False), (answer["action"], answer["kind"], answer["published"])
        )
        self.assertEqual(
            "Changed through the command line", data(self.plugin / "plugin.json")["description"]
        )

    def test_a_refusal_prints_the_reason_and_exits_one_without_writes(self):
        before = snapshot(self.plugin, self.market)
        result = self.run_cli("--root", str(self.plugin), "--name", "Not Kebab")
        self.assertEqual(1, result.returncode)
        self.assertIn(
            "The modify action could not be completed, because the technical name is not valid.",
            result.stderr,
        )
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_no_value_is_an_invalid_call(self):
        result = self.run_cli("--root", str(self.plugin))
        self.assertEqual(1, result.returncode)
        self.assertIn("the call is incomplete or contains an unknown option", result.stderr)


if __name__ == "__main__":
    unittest.main()

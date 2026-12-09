"""R21: the associate operation - a plugin belongs to exactly one marketplace; fictional repositories only.

The identity of the marketplace is part of the committed config.json, the path of its checkout lives in the ignored
.project/plugins/plugin-manager/local.json."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from tests.support.workflow_fixture import ROOT, WorkflowFixture, flow

LOCAL = ".project/plugins/plugin-manager/local.json"
CONFIG = ".project/plugins/plugin-manager/config.json"


def snapshot(*roots):
    return {
        str(p): p.read_bytes()
        for base in roots
        for p in sorted(base.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(base).parts
    }


class AssociateBase(WorkflowFixture, unittest.TestCase):
    def second_market(self, name="second-market"):
        path = self.repo(name)
        flow.create_marketplace(path, name, "Second Fictional Market", "Fictional Publisher")
        return path

    def configured(self):
        self.create_configured()

    def local(self, plugin=None):
        return json.loads(((plugin or self.plugin) / LOCAL).read_text())

    def config(self, plugin=None):
        return json.loads(((plugin or self.plugin) / CONFIG).read_text())


class AssociateTests(AssociateBase):
    def test_creation_binds_one_marketplace_identity_and_local_path(self):
        self.configured()
        self.assertEqual(
            {"schema_version": 1, "marketplace_path": os.path.relpath(self.market, self.plugin)},
            self.local(),
        )
        config = self.config()
        self.assertEqual(2, config["schema_version"])
        self.assertEqual(
            {"name": "fictional-market"}, config["marketplace"]
        )  # the identity of a marketplace is its name
        self.assertFalse(
            (self.plugin / ".local/marketplace.json").exists()
        )  # the plugin-side .local file is gone

    def test_association_with_the_same_marketplace_is_idempotent(self):
        self.configured()
        before = snapshot(self.plugin, self.market)
        result = flow.associate(self.plugin, self.market)
        self.assertEqual(
            ([], False, False),
            (result["changed"], result["published"], result["old_catalog_entry_remains"]),
        )
        self.assertEqual(
            ("fictional-market", "fictional-market"), (result["from"]["name"], result["to"]["name"])
        )
        self.assertEqual(before, snapshot(self.plugin, self.market))
        self.assertIn(
            "No committed file changed", result["next"]
        )  # nothing versioned was written, so none is claimed (R21)
        self.assertNotIn("config.json", result["next"])

    def test_fresh_clone_writes_only_the_local_path_and_no_tools(self):
        self.configured()
        (self.plugin / LOCAL).unlink()
        before_config = (self.plugin / CONFIG).read_bytes()
        (self.plugin / "Makefile").write_text("custom-check:\n\t@echo preserved\n")
        before_market = snapshot(self.market)
        result = flow.associate(self.plugin, self.market)
        after_market = snapshot(self.market)
        self.assertEqual(
            [],
            [
                k
                for k in after_market
                if before_market.get(k) != after_market[k]
                and not k.endswith(".local/marketplace.json")
            ],
        )  # catalog and host catalogs stay
        self.assertEqual(
            [str(self.plugin / LOCAL)], [c for c in result["changed"] if c.endswith("local.json")]
        )
        self.assertEqual(
            before_config, (self.plugin / CONFIG).read_bytes()
        )  # identity is already committed
        self.assertEqual(
            "custom-check:\n\t@echo preserved\n", (self.plugin / "Makefile").read_text()
        )  # no tools are written
        self.assertEqual(
            os.path.relpath(self.market, self.plugin), self.local()["marketplace_path"]
        )
        self.assertIn(
            "No committed file changed", result["next"]
        )  # only the ignored local.json (and the ignored mapping) were written
        self.assertNotIn("marketplace.json", result["next"])

    def test_moved_checkout_of_the_same_marketplace_only_updates_the_path(self):
        self.configured()
        moved = self.root / "moved-market"
        shutil.copytree(self.market, moved)
        shutil.rmtree(self.market)
        before_config = (self.plugin / CONFIG).read_bytes()
        before_market = snapshot(moved)
        result = flow.associate(self.plugin, moved)
        after_market = snapshot(moved)
        self.assertEqual(
            [],
            [
                k
                for k in after_market
                if before_market.get(k) != after_market[k]
                and not k.endswith(".local/marketplace.json")
            ],
        )  # catalog and host catalogs stay
        self.assertFalse(result["old_catalog_entry_remains"])
        self.assertEqual(os.path.relpath(moved, self.plugin), self.local()["marketplace_path"])
        self.assertEqual(before_config, (self.plugin / CONFIG).read_bytes())

    def test_moved_plugin_folder_of_the_same_marketplace_only_rewrites_the_paths(self):  # R21
        self.configured()
        moved = self.root / "deeper" / "moved-plugin"
        moved.parent.mkdir()
        shutil.copytree(self.plugin, moved)
        shutil.rmtree(self.plugin)
        recorded = json.loads((self.market / ".local/marketplace.json").read_text())["sources"][
            "new-plugin"
        ]
        self.assertEqual(
            "../new-plugin", recorded
        )  # the marketplace still points to the former folder
        before_market = snapshot(self.market)
        before_config = (moved / CONFIG).read_bytes()
        result = flow.associate(moved, self.market)
        self.assertEqual(
            ("fictional-market", "fictional-market", False, False),
            (
                result["from"]["name"],
                result["to"]["name"],
                result["renamed"],
                result["old_catalog_entry_remains"],
            ),
        )
        self.assertEqual(
            "../deeper/moved-plugin",
            json.loads((self.market / ".local/marketplace.json").read_text())["sources"][
                "new-plugin"
            ],
        )
        self.assertEqual(
            {"schema_version": 1, "marketplace_path": "../../market"},
            json.loads((moved / LOCAL).read_text()),
        )
        self.assertEqual(before_config, (moved / CONFIG).read_bytes())
        after_market = snapshot(self.market)
        self.assertEqual(
            [str(self.market / ".local/marketplace.json")],
            [k for k in after_market if before_market.get(k) != after_market[k]],
        )

    def test_moved_marketplace_folder_with_another_relative_position_only_rewrites_the_paths(
        self,
    ):  # R21
        self.configured()
        moved = self.root / "deeper" / "moved-market"
        moved.parent.mkdir()
        shutil.copytree(self.market, moved)
        shutil.rmtree(self.market)
        before_config = (self.plugin / CONFIG).read_bytes()
        flow.associate(self.plugin, moved)
        self.assertEqual(
            "../../new-plugin",
            json.loads((moved / ".local/marketplace.json").read_text())["sources"]["new-plugin"],
        )
        self.assertEqual(
            {"schema_version": 1, "marketplace_path": "../deeper/moved-market"},
            json.loads((self.plugin / LOCAL).read_text()),
        )
        self.assertEqual(before_config, (self.plugin / CONFIG).read_bytes())

    def test_change_moves_the_association_in_one_step(self):
        self.configured()
        second = self.second_market()
        result = flow.associate(self.plugin, second)
        self.assertEqual(
            ("fictional-market", "second-market", False, False),
            (
                result["from"]["name"],
                result["to"]["name"],
                result["published"],
                result["old_catalog_entry_remains"],
            ),
        )
        self.assertIn("push", result["next"])
        self.assertIn(
            "config.json", result["next"]
        )  # committed files changed: the person has to know
        self.assertEqual(
            {"schema_version": 1, "marketplace_path": os.path.relpath(second, self.plugin)},
            self.local(),
        )
        self.assertEqual("second-market", self.config()["marketplace"]["name"])
        old = json.loads((self.market / "marketplace.json").read_text())
        new = json.loads((second / "marketplace.json").read_text())
        self.assertEqual([], [e for e in old["plugins"] if e["name"] == "new-plugin"])
        self.assertEqual(["new-plugin"], [e["name"] for e in new["plugins"]])
        self.assertNotIn(
            "new-plugin",
            json.loads((self.market / ".local/marketplace.json").read_text()).get("sources", {}),
        )
        self.assertEqual(
            os.path.relpath(self.plugin, second),
            json.loads((second / ".local/marketplace.json").read_text())["sources"]["new-plugin"],
        )
        for market, config in (
            (self.market, old),
            (second, new),
        ):  # both host catalogs of both marketplaces are regenerated
            for path, data in flow.catalog_files(market, config).items():
                self.assertEqual(data, path.read_bytes(), str(path))
        self.assertEqual(
            "second-market-dev", self.make(second, "install-local", "codex")["marketplace"]
        )

    def test_failed_write_rolls_back_all_three_repositories(self):
        self.configured()
        second = self.second_market()
        before = snapshot(self.plugin, self.market, second)
        real, calls = os.replace, {"n": 0}

        def failing(source, destination):
            calls["n"] += 1
            if calls["n"] > 3:
                raise OSError("forced failure")
            return real(source, destination)

        with patch.object(flow.os, "replace", side_effect=failing):
            with self.assertRaises(OSError):
                flow.associate(self.plugin, second)
        self.assertGreater(calls["n"], 3)
        self.assertEqual(
            before, snapshot(self.plugin, self.market, second)
        )  # config.json and local.json included

    def test_a_change_of_the_marketplace_replaces_the_recorded_address(self):  # R35
        self.configured()
        settings = self.plugin / "docs/documentation.json"

        def recorded():
            return json.loads(settings.read_text()).get("marketplace_url")

        self.assertEqual("https://github.com/example/market", recorded())
        second = self.second_market()
        result = flow.associate(self.plugin, second)
        self.assertEqual("https://github.com/example/second-market", recorded())
        self.assertIn(str(settings), result["changed"])
        third = self.second_market("third-market")
        subprocess.run(["git", "-C", str(third), "remote", "remove", "origin"], check=True)
        flow.associate(self.plugin, third)
        self.assertNotIn(
            "marketplace_url", json.loads(settings.read_text())
        )  # docs then states the address as open

    def test_missing_old_marketplace_is_refused_unless_dropped_explicitly(self):
        self.configured()
        second = self.second_market()
        shutil.rmtree(self.market)
        before = snapshot(self.plugin, second)
        with self.assertRaisesRegex(ValueError, "drop-missing-old"):
            flow.associate(self.plugin, second)
        self.assertEqual(before, snapshot(self.plugin, second))
        result = flow.associate(self.plugin, second, drop_missing_old=True)
        self.assertTrue(result["old_catalog_entry_remains"])
        self.assertEqual(
            {"marketplace": "fictional-market", "plugin": self.plugin.name},
            result["old_catalog_entry"],
        )
        self.assertEqual("second-market", self.config()["marketplace"]["name"])
        self.assertEqual(os.path.relpath(second, self.plugin), self.local()["marketplace_path"])
        self.assertEqual(
            ["new-plugin"],
            [e["name"] for e in json.loads((second / "marketplace.json").read_text())["plugins"]],
        )

    def test_old_catalog_entry_of_a_different_repository_blocks_the_change(self):
        self.configured()
        second = self.second_market()
        config = json.loads((self.market / "marketplace.json").read_text())
        config["plugins"][0]["repository"] = "https://github.com/example/another-repo.git"
        (self.market / "marketplace.json").write_bytes(flow.encode(config))
        before = snapshot(self.plugin, self.market, second)
        with self.assertRaises(ValueError):
            flow.associate(self.plugin, second)
        self.assertEqual(before, snapshot(self.plugin, self.market, second))

    def test_a_second_checkout_with_the_same_name_is_the_same_marketplace(self):
        self.configured()
        moved = self.repo("moved-market")
        flow.create_marketplace(
            moved, "fictional-market", "Fictional Market", "Fictional Publisher"
        )
        result = flow.associate(
            self.plugin, moved
        )  # the name is the identity: a moved or fresh checkout only gets the new path
        self.assertEqual(
            ("fictional-market", "fictional-market"), (result["from"]["name"], result["to"]["name"])
        )
        self.assertEqual(os.path.relpath(moved, self.plugin), self.local()["marketplace_path"])
        self.assertEqual("fictional-market", self.config()["marketplace"]["name"])

    def rename_market(self):
        """The marketplace is renamed in place (R24), the way a person does it."""
        from tests.integration.modify.test_modify import load_modify

        helper = flow.state_helper()
        helper.record(
            helper.Context(flow.ctx, "plugin-manager"),
            str(self.market),
            "marketplace",
            "fictional-market",
        )
        load_modify().modify(self.market, name="renamed-market")

    def test_renamed_marketplace_at_the_same_checkout_is_an_identity_update_only(self):  # R21
        self.configured()
        self.rename_market()
        before_market = snapshot(self.market)
        before_local = (self.plugin / LOCAL).read_bytes()
        result = flow.associate(self.plugin, self.market)
        self.assertEqual(
            ("fictional-market", "renamed-market", True, False),
            (
                result["from"]["name"],
                result["to"]["name"],
                result["renamed"],
                result["old_catalog_entry_remains"],
            ),
        )
        self.assertEqual("renamed-market", self.config()["marketplace"]["name"])
        self.assertEqual(
            before_local, (self.plugin / LOCAL).read_bytes()
        )  # same checkout, same path
        self.assertEqual(before_market, snapshot(self.market))  # no entry and no catalog change

    def test_renamed_marketplace_that_no_longer_lists_the_plugin_is_refused(self):  # R21
        self.configured()
        self.rename_market()
        config = json.loads((self.market / "marketplace.json").read_text())
        config["plugins"] = []
        (self.market / "marketplace.json").write_bytes(flow.encode(config))
        subprocess.run(
            [sys.executable, "-B", "scripts/marketplace.py", "sync"],
            cwd=self.market,
            check=True,
            capture_output=True,
        )
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("not_listed", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_renamed_marketplace_never_rewrites_a_tracked_local_file(self):  # R21
        self.configured()
        self.rename_market()
        subprocess.run(
            ["git", "-C", str(self.plugin), "add", "-f", LOCAL], check=True, capture_output=True
        )
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("private_file_tracked", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_a_workpackage_configured_as_marketplace_is_not_a_plugin_to_associate(self):  # R21
        self.configured()
        config = self.config()
        config["kind"], config["marketplace"] = "marketplace", None
        (self.plugin / CONFIG).write_bytes(flow.encode(config))
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("not_a_plugin", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_manifest_that_differs_from_origin_or_evidence_is_refused(self):  # R21
        self.configured()
        evidence = self.config()
        evidence["artifact"] = "another-plugin"
        (self.plugin / CONFIG).write_bytes(flow.encode(evidence))
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("identity_differs", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))
        evidence["artifact"] = "new-plugin"
        (self.plugin / CONFIG).write_bytes(flow.encode(evidence))
        subprocess.run(
            [
                "git",
                "-C",
                str(self.plugin),
                "remote",
                "set-url",
                "origin",
                "https://github.com/example/elsewhere.git",
            ],
            check=True,
        )
        before = snapshot(self.plugin, self.market)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("identity_differs", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_target_must_be_a_marketplace_and_separate_from_the_plugin(self):  # R21
        self.configured()
        plain = self.repo("plain-repo")
        self.create_configured(self.repo("other-plugin"))
        for target, code in (
            (plain, "marketplace_missing"),
            (self.root / "other-plugin", "plugin_not_marketplace"),
        ):
            with self.subTest(target=target.name):
                before = snapshot(self.plugin, self.market)
                with self.assertRaises(ValueError) as caught:
                    flow.associate(self.plugin, target)
                self.assertEqual(code, caught.exception.code)
                self.assertEqual(before, snapshot(self.plugin, self.market))
        both = self.repo(
            "plugin-and-catalog"
        )  # a plugin repository that also holds a marketplace.json is no marketplace
        (both / "marketplace.json").write_bytes((self.market / "marketplace.json").read_bytes())
        (both / "plugin.json").write_bytes((self.plugin / "plugin.json").read_bytes())
        before = snapshot(self.plugin, self.market, both)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, both)
        self.assertEqual("plugin_not_marketplace", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market, both))
        for target in (self.plugin, self.plugin / "nested"):  # the repository of the plugin itself
            with self.subTest(target=target.name):
                before = snapshot(self.plugin, self.market)
                with self.assertRaises(ValueError) as caught:
                    flow.associate(self.plugin, target)
                self.assertEqual("same_repository", caught.exception.code)
                self.assertEqual(before, snapshot(self.plugin, self.market))

    def listed_elsewhere(self, **entry):
        """A second marketplace whose catalog lists one more plugin entry (both host catalogs regenerated)."""
        second = self.second_market()
        config = json.loads((second / "marketplace.json").read_text())
        config["plugins"].append(
            dict(
                {
                    "name": "listed-plugin",
                    "displayName": "Listed",
                    "description": "Fictional",
                    "repository": "https://github.com/example/listed.git",
                },
                **entry,
            )
        )
        (second / "marketplace.json").write_bytes(flow.encode(config))
        for path, data in flow.catalog_files(second, config).items():
            path.write_bytes(data)
        return second

    def assert_refused_with(self, code, target):
        before = snapshot(self.plugin, self.market, target)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, target)
        self.assertEqual(code, caught.exception.code)
        self.assertEqual(
            before, snapshot(self.plugin, self.market, target)
        )  # nothing is written before the refusal

    def test_a_target_that_lists_the_plugin_name_for_another_repository_is_refused_before_any_write(
        self,
    ):  # R21
        self.configured()
        self.assert_refused_with(
            "name_taken",
            self.listed_elsewhere(
                name="new-plugin", repository="https://github.com/example/another-repo.git"
            ),
        )

    def test_a_target_that_lists_the_repository_under_another_name_is_refused_before_any_write(
        self,
    ):  # R21
        self.configured()
        repository = (
            flow.repository_url(json.loads((self.plugin / "plugin.json").read_text())["repository"])
            + ".git"
        )
        self.assert_refused_with("repository_listed", self.listed_elsewhere(repository=repository))

    def test_a_target_whose_checkout_mapping_names_another_folder_is_refused_before_any_write(
        self,
    ):  # R21
        self.configured()
        second = self.second_market()
        (second / ".local").mkdir(exist_ok=True)
        (second / ".local/marketplace.json").write_text(
            json.dumps({"sources": {"new-plugin": "../somewhere-else"}})
        )
        self.assert_refused_with("checkout_differs", second)

    def test_a_target_without_a_name_is_refused_before_any_write(self):  # R21
        self.configured()
        second = self.second_market()
        config = json.loads((second / "marketplace.json").read_text())
        del config["name"]
        (second / "marketplace.json").write_bytes(flow.encode(config))
        self.assert_refused_with("marketplace_unnamed", second)

    def test_tracked_local_configuration_blocks_the_change(self):
        self.configured()
        second = self.second_market()
        (second / ".local").mkdir(exist_ok=True)
        (second / ".local/marketplace.json").write_text('{"sources": {}}\n')
        subprocess.run(
            ["git", "-C", str(second), "add", "-f", ".local/marketplace.json"], check=True
        )
        before = snapshot(self.plugin, self.market, second)
        with self.assertRaisesRegex(ValueError, "tracked"):
            flow.associate(self.plugin, second)
        self.assertEqual(before, snapshot(self.plugin, self.market, second))
        subprocess.run(
            ["git", "-C", str(second), "rm", "-q", "--cached", ".local/marketplace.json"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(self.plugin), "add", "-f", LOCAL], check=True
        )  # the machine path must never be committed
        with self.assertRaisesRegex(ValueError, "tracked"):
            flow.associate(self.plugin, second)

    def test_unsuitable_marketplace_side_mapping_is_refused_with_its_code_before_any_write(
        self,
    ):  # R21, R1
        self.configured()
        second = self.second_market()
        (second / ".local").mkdir(exist_ok=True)
        for content in (
            {"sources": []},
            {"sources": None},
            {"sources": "x"},
            {"sources": {"new-plugin": 5}},
            {"sources": {"other": ""}},
        ):
            with self.subTest(content=content):
                (second / ".local/marketplace.json").write_bytes(flow.encode(content))
                self.assert_refused_with("LOCAL_SOURCES_INVALID", second)

    def test_unsuitable_mapping_of_the_previous_marketplace_is_refused_before_any_write(
        self,
    ):  # R21, R1
        self.configured()
        second = self.second_market()
        (self.market / ".local/marketplace.json").write_bytes(
            flow.encode({"sources": ["new-plugin"]})
        )
        before = snapshot(self.plugin, self.market, second)
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, second)
        self.assertEqual("LOCAL_SOURCES_INVALID", caught.exception.code)
        self.assertEqual(before, snapshot(self.plugin, self.market, second))

    def test_unsupported_local_formats_are_refused_and_never_migrated(self):
        self.configured()
        second = self.second_market()
        for content in (
            {"marketplace": "../market"},
            {"schema_version": 1, "marketplace_path": "../m", "marketplaces": {}},
            {"schema_version": 2, "marketplace_path": "../m"},
            {"schema_version": 1, "marketplace_path": 5},
        ):
            with self.subTest(content=content):
                (self.plugin / LOCAL).write_bytes(flow.encode(content))
                before = snapshot(self.plugin, self.market, second)
                with self.assertRaises(ValueError) as caught:
                    flow.associate(self.plugin, second)
                self.assertEqual("unsupported_format", caught.exception.code)
                self.assertEqual(before, snapshot(self.plugin, self.market, second))

    def test_former_plugin_side_local_file_is_not_read_and_not_touched(self):
        self.configured()
        legacy = self.plugin / ".local/marketplace.json"
        legacy.parent.mkdir(exist_ok=True)
        legacy.write_text('{"marketplaces": {"x": "../x"}, "marketplace": "../x"}')
        flow.associate(
            self.plugin, self.market
        )  # not read: the unsupported old content neither blocks nor is migrated
        self.assertEqual(
            '{"marketplaces": {"x": "../x"}, "marketplace": "../x"}', legacy.read_text()
        )

    def test_requires_the_configuration_evidence_of_a_plugin(self):
        self.create()  # created but never recorded: no config.json yet
        with self.assertRaises(ValueError) as caught:
            flow.associate(self.plugin, self.market)
        self.assertEqual("not_configured", caught.exception.code)
        self.record()
        config = self.config()
        config["schema_version"] = 1
        del config["marketplace"]
        (self.plugin / CONFIG).write_bytes(flow.encode(config))
        before = snapshot(self.plugin, self.market)
        with self.assertRaisesRegex(ValueError, "Unsupported configuration evidence"):
            flow.associate(self.plugin, self.market)
        self.assertEqual(before, snapshot(self.plugin, self.market))

    def test_local_json_is_ignored_for_the_plugin_only(self):
        self.configured()
        self.assertIn(
            "/.project/plugins/*/local.json", (self.plugin / ".gitignore").read_text().splitlines()
        )
        self.assertNotIn(
            "/.project/plugins/*/local.json", (self.market / ".gitignore").read_text().splitlines()
        )
        ignored = subprocess.run(["git", "-C", str(self.plugin), "check-ignore", "-q", LOCAL])
        self.assertEqual(0, ignored.returncode)
        self.assertNotEqual(
            0,
            subprocess.run(
                ["git", "-C", str(self.plugin), "check-ignore", "-q", CONFIG]
            ).returncode,
        )  # config is committed

    def test_cli_has_associate_and_no_configure(self):
        self.configured()
        second = self.second_market()
        script = str(ROOT / "skills/_shared/scripts/workflows.py")
        run = subprocess.run(
            [
                sys.executable,
                "-B",
                script,
                "associate",
                "--root",
                str(self.plugin),
                "--marketplace",
                str(second),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, run.returncode, run.stderr)
        self.assertEqual(
            ("associate", False),
            (json.loads(run.stdout)["action"], json.loads(run.stdout)["published"]),
        )
        old = subprocess.run(
            [
                sys.executable,
                "-B",
                script,
                "configure",
                "--root",
                str(self.plugin),
                "--marketplace",
                str(second),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, old.returncode)  # the former operation is gone, no alias
        self.assertIn("the call is incomplete or contains an unknown option", old.stderr)
        self.assertFalse(hasattr(flow, "configure"))


if __name__ == "__main__":
    unittest.main()

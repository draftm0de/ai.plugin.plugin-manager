"""Acceptance tests R15-R17: workpackage configuration evidence per running plugin (fictional projects only)."""

import json
import os
import unittest

from tests.support.project_setup_fixture import RuleSandbox, tree

PLUGIN = "plugin-manager"
EVIDENCE = ".project/plugins/" + PLUGIN + "/config.json"
SKELETON = ".project/plugins/" + PLUGIN + "/skeleton.json"
OLD_LOCK = ".project/plugin.skeleton.lock.json"


class WorkpackageBase(unittest.TestCase):
    def setUp(self):
        self.box = RuleSandbox().make(configured=False)
        self.addCleanup(self.box.close)
        self.p = self.box.project

    def status(self, plugin=PLUGIN):
        code, data, result = self.box.call("status", plugin=plugin)
        return code, data, result

    def language(self, tag="de"):
        code, data, result = self.box.call("language", "--language", tag)
        self.assertEqual(0, code, result.stderr + result.stdout)

    def evidence(self, path=EVIDENCE, **override):
        data = {
            "schema_version": 2,
            "plugin": PLUGIN,
            "kind": "plugin",
            "artifact": "demo-plugin",
            "configured_at": "2026-11-22T10:00:00Z",
            "marketplace": {"name": "fictional-market"},
        }
        data.update(override)
        target = self.p / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data))


class ConfigurationEvidenceTests(WorkpackageBase):
    def test_language_missing_has_priority_over_configuration(self):
        _, data, _ = self.status()
        self.assertEqual("language", data["next"])

    def test_root_plugin_json_is_not_evidence(self):
        self.language()
        _, data, _ = self.status()
        self.assertTrue((self.p / "plugin.json").exists())
        self.assertEqual("configure", data["next"])
        self.assertEqual(
            {"plugin": PLUGIN, "configured": False, "kind": None}, data["configuration"]
        )

    def test_valid_evidence_configures_the_workpackage_for_that_kind(self):
        self.language()
        self.evidence()
        _, data, _ = self.status()
        self.assertNotEqual("configure", data["next"])
        self.assertEqual(
            {"plugin": PLUGIN, "configured": True, "kind": "plugin"}, data["configuration"]
        )

    def test_evidence_of_another_plugin_does_not_configure_this_one(self):
        self.language()
        self.evidence(".project/plugins/other-plugin/config.json", plugin="other-plugin")
        _, data, _ = self.status()
        self.assertEqual("configure", data["next"])
        _, other, _ = self.status("other-plugin")
        self.assertTrue(other["configuration"]["configured"])

    def test_marketplace_kind_allows_root_marketplace_json(self):
        self.language()
        self.evidence(kind="marketplace", artifact="demo-marketplace", marketplace=None)
        (self.p / "plugin.json").unlink()
        (self.p / "marketplace.json").write_text(json.dumps({"name": "demo-marketplace"}))
        code, data, _ = self.status()
        self.assertEqual(
            (0, True, "marketplace"), (code, data["ok"], data["configuration"]["kind"])
        )

    def test_invalid_evidence_stops_without_writes(self):
        self.language()
        for override in (
            {"kind": "website"},
            {"extra": 1},
            {"schema_version": 1},
            {"plugin": "other-plugin"},
            {"artifact": 5},
            {"configured_at": "yesterday"},
            # R21: a plugin belongs to exactly one marketplace; the identity is required and strict
            {"marketplace": None},
            {"marketplace": {}},
            {"marketplace": "fictional-market"},
            {"marketplace": {"name": "Bad Name"}},
            {
                "marketplace": {
                    "name": "fictional-market",
                    "repository": "https://github.com/fictional/market.git",
                }
            },  # the name is the identity
            {"marketplace": {"name": "fictional-market", "path": "../m"}},
        ):
            with self.subTest(override=override):
                self.evidence(**override)
                before = tree(self.p)
                code, data, _ = self.status()
                self.assertEqual((1, False, "stop"), (code, data["ok"], data["next"]))
                self.assertIn(EVIDENCE, data["conflicts"][0]["reason"])
                self.assertEqual(before, tree(self.p))

    def test_schema_1_evidence_and_a_marketplace_on_a_marketplace_kind_are_unsupported(self):
        self.language()
        self.evidence(
            kind="marketplace", artifact="demo-marketplace", marketplace={"name": "a-market"}
        )
        code, data, _ = self.status()
        self.assertEqual((1, "stop"), (code, data["next"]))
        self.assertIn("marketplace must be null", data["conflicts"][0]["reason"])
        old = {
            k: v
            for k, v in json.loads((self.p / EVIDENCE).read_text()).items()
            if k != "marketplace"
        }
        old["schema_version"] = 1
        (self.p / EVIDENCE).write_text(json.dumps(old))
        before = tree(self.p)
        code, data, _ = self.status()
        self.assertEqual(
            (1, "stop", "unsupported_format"), (code, data["next"], data["conflicts"][0]["code"])
        )
        self.assertEqual(before, tree(self.p))  # never migrated

    def test_corrupt_evidence_is_a_conflict_not_missing(self):
        self.language()
        (self.p / EVIDENCE).parent.mkdir(parents=True)
        (self.p / EVIDENCE).write_text("{not json")
        code, data, _ = self.status()
        self.assertEqual((1, "stop"), (code, data["next"]))

    def test_evidence_of_the_wrong_type_or_unreadable_is_a_conflict_without_writes(self):
        """R15: a directory, a symbolic link and an unreadable file in place of config.json stop as a conflict and stay unchanged."""
        self.language()
        target = self.p / EVIDENCE
        target.parent.mkdir(parents=True)
        for kind in ("directory", "symlink", "unreadable"):
            with self.subTest(kind=kind):
                if target.is_symlink() or target.is_file():
                    target.chmod(0o600)
                    target.unlink()
                elif target.is_dir():
                    target.rmdir()
                if kind == "directory":
                    target.mkdir()
                elif kind == "symlink":
                    real = self.p / "real-config.json"
                    real.write_text(json.dumps({"schema_version": 2}))
                    target.symlink_to(real)
                else:
                    if os.geteuid() == 0:
                        self.skipTest("a file cannot be made unreadable for the superuser")
                    target.write_text("{}")
                    target.chmod(0)
                before = tree(self.p)
                code, data, _ = self.status()
                self.assertEqual((1, False, "stop"), (code, data["ok"], data["next"]))
                self.assertTrue(data["conflicts"])
                self.assertEqual(before, tree(self.p))
        target.chmod(0o600)


class RecordTests(WorkpackageBase):
    """R15: `record` writes the evidence only after a configuration run and, for a kind that needs a marketplace, only with the association."""

    REPOSITORY = "https://github.com/example/demo-plugin"

    def associate(self, listed=True):
        """A fictional marketplace checkout next to the plugin and the ignored local.json that names it."""
        market = self.box.base / "market"
        market.mkdir()
        entries = (
            [{"name": "demo-plugin", "repository": self.REPOSITORY + ".git"}] if listed else []
        )
        (market / "marketplace.json").write_text(
            json.dumps({"name": "fictional-market", "plugins": entries})
        )
        (self.p / "plugin.json").write_text(
            json.dumps({"name": "demo-plugin", "repository": self.REPOSITORY})
        )
        local = self.p / ".project/plugins" / PLUGIN / "local.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(json.dumps({"schema_version": 1, "marketplace_path": "../market"}))

    def record(self, *args):
        return self.box.call("record", *args)

    def test_a_plugin_records_all_its_facts_and_the_name_of_its_marketplace_but_never_a_path(self):
        self.language()
        self.associate()
        code, data, result = self.record("--kind", "plugin", "--artifact", "demo-plugin")
        self.assertEqual((0, True), (code, data["ok"]), result.stderr)
        self.assertEqual([EVIDENCE], data["created"]["files"])
        text = (self.p / EVIDENCE).read_text()
        written = json.loads(text)
        self.assertEqual(
            {"schema_version", "plugin", "kind", "artifact", "configured_at", "marketplace"},
            set(written),
        )
        self.assertEqual(
            (2, PLUGIN, "plugin", "demo-plugin", {"name": "fictional-market"}),
            (
                written["schema_version"],
                written["plugin"],
                written["kind"],
                written["artifact"],
                written["marketplace"],
            ),
        )
        self.assertRegex(written["configured_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        for private in ("../market", "marketplace_path", str(self.box.base)):
            self.assertNotIn(
                private, text
            )  # the machine-specific path stays in the ignored local file
        _, status, _ = self.status()
        self.assertEqual(
            {"plugin": PLUGIN, "configured": True, "kind": "plugin"}, status["configuration"]
        )

    def test_a_marketplace_records_no_marketplace_of_its_own(self):
        self.language()
        (self.p / "plugin.json").unlink()
        (self.p / "marketplace.json").write_text(json.dumps({"name": "demo-marketplace"}))
        code, data, result = self.record("--kind", "marketplace", "--artifact", "demo-marketplace")
        self.assertEqual((0, True), (code, data["ok"]), result.stderr)
        written = json.loads((self.p / EVIDENCE).read_text())
        self.assertEqual(
            ("marketplace", "demo-marketplace", None),
            (written["kind"], written["artifact"], written["marketplace"]),
        )

    def test_without_a_valid_association_the_run_is_refused_and_nothing_is_written(self):
        self.language("en")  # the message follows the saved operator language
        (self.p / "plugin.json").write_text(
            json.dumps({"name": "demo-plugin", "repository": self.REPOSITORY})
        )
        for prepare in (
            lambda: None,
            lambda: self.associate(listed=False),
        ):  # no local.json at all; a marketplace that does not list the plugin
            prepare()
            before = tree(self.p)
            code, stdout, stderr = self.box.fails(
                "record", "--kind", "plugin", "--artifact", "demo-plugin"
            )
            self.assertEqual((1, ""), (code, stdout))
            self.assertIn(
                "no marketplace lists this plugin with its repository address yet", stderr
            )
            self.assertIn(
                "catalog of the marketplace folder you selected", stderr
            )  # a way out that can be taken
            self.assertNotIn("assign a marketplace", stderr)
            self.assertIn("/plugin-manager:setup (in Codex: $plugin-manager:setup)", stderr)
            self.assertEqual(before, tree(self.p))
            self.assertFalse((self.p / EVIDENCE).exists())

    def test_an_unknown_kind_or_a_product_with_another_name_is_refused_before_any_write(self):
        self.language()
        self.associate()
        before = tree(self.p)
        for args in (
            ("--kind", "website", "--artifact", "demo-plugin"),
            ("--kind", "plugin", "--artifact", "other-name"),
            ("--kind", "plugin", "--artifact", "Bad Name"),
        ):
            with self.subTest(args=args):
                code, stdout, stderr = self.box.fails("record", *args)
                self.assertEqual((1, ""), (code, stdout))
                self.assertTrue(stderr.strip())
                self.assertEqual(before, tree(self.p))

    def test_a_repeated_record_changes_nothing_and_a_different_one_is_refused(self):
        self.language()
        self.associate()
        self.record("--kind", "plugin", "--artifact", "demo-plugin")
        before = tree(self.p)
        code, data, _ = self.record("--kind", "plugin", "--artifact", "demo-plugin")
        self.assertEqual((0, []), (code, data["created"]["files"]))
        self.assertEqual(before, tree(self.p))
        code, stdout, stderr = self.box.fails(
            "record", "--kind", "marketplace", "--artifact", "demo-plugin"
        )
        self.assertEqual((1, ""), (code, stdout))
        self.assertEqual(before, tree(self.p))


class SkeletonEvidenceTests(WorkpackageBase):
    def test_old_lock_location_is_rejected_before_writes(self):
        self.language()
        self.evidence()
        (self.p / OLD_LOCK).write_text(json.dumps({"schema_version": 2, "files": {}}))
        before = tree(self.p)
        code, data, _ = self.status()
        self.assertEqual((1, "stop"), (code, data["next"]))
        self.assertTrue(data["conflicts"][0]["path"].endswith(OLD_LOCK))
        code, data, _ = self.box.call("setup")
        self.assertEqual(1, code)
        self.assertEqual(before, tree(self.p))

    def test_setup_records_skeleton_evidence_per_plugin(self):
        self.language()
        self.evidence()
        code, data, result = self.box.call("setup")
        self.assertEqual((0, True), (code, data["ok"]), result.stderr + result.stdout)
        self.assertTrue((self.p / SKELETON).is_file())
        self.assertFalse((self.p / OLD_LOCK).exists())
        recorded = json.loads((self.p / SKELETON).read_text())
        self.assertEqual(2, recorded["schema_version"])
        self.assertTrue(recorded["files"])

    def test_skeleton_is_not_started_before_configuration(self):
        self.language()
        _, data, _ = self.status()
        self.assertEqual("configure", data["next"])  # configure outranks skeleton
        self.assertFalse((self.p / SKELETON).exists())

    def test_configured_and_in_sync_is_ready(self):
        self.language()
        self.evidence()
        (self.p / "docs").mkdir(exist_ok=True)
        self.box.call("setup")
        _, data, _ = self.status()
        self.assertEqual("ready", data["next"])


if __name__ == "__main__":
    unittest.main()

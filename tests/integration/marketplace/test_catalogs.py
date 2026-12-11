"""marketplace.py: the host catalogs written from marketplace.json. Fictional data only."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.support.marketplace_tools import marketplace as engine

CATALOGS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json")


def entry(name="fictional-plugin"):
    return {
        "name": name,
        "displayName": "Fictional Plugin",
        "description": "Fictional plugin",
        "repository": "https://github.com/example/" + name + ".git",
    }


def configuration(*plugins):
    return {
        "name": "fictional-market",
        "displayName": "Fictional Market",
        "owner": {"name": "Fixture"},
        "plugins": list(plugins),
    }


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def write(self, config):
        (self.root / "marketplace.json").write_text(json.dumps(config))

    def files(self):
        return {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_each_plugin_has_a_remote_source_in_both_catalogs_and_no_version_pin(self):
        self.write(configuration(entry(), entry("fictional-extra")))
        catalogs = engine.expected(self.root)
        self.assertEqual(set(CATALOGS), set(catalogs))
        for catalog in catalogs.values():
            self.assertEqual(
                ["fictional-plugin", "fictional-extra"],
                [item["name"] for item in catalog["plugins"]],
            )
            for item in catalog["plugins"]:
                self.assertEqual(
                    {"source": "url", "url": entry(item["name"])["repository"]},
                    item["source"],
                )
                self.assertNotIn("version", item)
        self.assertEqual(
            "Fictional Plugin", catalogs[CATALOGS[0]]["plugins"][0]["displayName"]
        )

    def test_sync_writes_the_catalogs_and_check_reports_drift(self):
        self.write(configuration(entry()))
        self.assertEqual(list(CATALOGS), engine.catalogs(self.root)["updated"])
        self.assertEqual([], engine.catalogs(self.root, check=True)["updated"])
        (self.root / CATALOGS[0]).write_text("{}")
        before = self.files()
        with self.assertRaisesRegex(ValueError, "CATALOG_STALE"):
            engine.catalogs(self.root, check=True)
        self.assertEqual(before, self.files())

    def test_a_version_pin_is_rejected_before_catalog_writes(self):
        for relative in CATALOGS:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("protected")
        for pinned in ("marketplace", "plugin"):
            with self.subTest(pinned=pinned):
                config = configuration(entry())
                (config if pinned == "marketplace" else config["plugins"][0])[
                    "version"
                ] = "1.0.0"
                self.write(config)
                before = self.files()
                with self.assertRaisesRegex(ValueError, "MARKETPLACE_VERSION_PINNED"):
                    engine.catalogs(self.root)
                self.assertEqual(before, self.files())

    def test_embedded_ambiguous_or_credentialed_entries_are_rejected(self):
        for change, code in (
            ({"path": "./plugins/fictional"}, "MARKETPLACE_ENTRY_EMBEDDED"),
            ({"path": "./plugins/../../external"}, "MARKETPLACE_ENTRY_EMBEDDED"),
            (
                {"repository": "https://token@github.com/example/repository.git"},
                "MARKETPLACE_ENTRY_REPOSITORY",
            ),
        ):
            with self.subTest(change=change):
                self.write(configuration(dict(entry(), **change)))
                with self.assertRaisesRegex(ValueError, code):
                    engine.expected(self.root)
        self.write(configuration(entry(), entry()))
        with self.assertRaisesRegex(ValueError, "MARKETPLACE_ENTRY_NAME"):
            engine.expected(self.root)


if __name__ == "__main__":
    unittest.main()

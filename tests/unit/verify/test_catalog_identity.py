"""A plugin whose name or display name differs from its marketplace catalog entry is reported before installation."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from tests.support.bound import Bound, rule_context

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SPEC = importlib.util.spec_from_file_location(
    "catalog_verifier", ROOT / "skills/_shared/scripts/verify/__init__.py"
)
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)

CTX = rule_context()
TEXTS = CTX.texts
verify = Bound(verify, CTX)
REPO = "https://github.com/example/ai.plugin.demo"


class CatalogIdentityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.plugin, self.market = (
            (base / "plugin").resolve(),
            (base / "market").resolve(),
        )
        for folder in (self.plugin / ".plugins/plugin-manager", self.market / ".local"):
            folder.mkdir(parents=True)
        self.write(
            self.plugin / "plugin.json",
            name="demo-manager",
            repository=REPO,
            extensions={"com.openai": {"interface": {"displayName": "Demo Manager"}}},
        )
        self.write(
            self.plugin / ".plugins/plugin-manager/local.json",
            schema_version=1,
            marketplace_path=str(self.market),
        )
        self.write(
            self.market / ".local/marketplace.json",
            sources={"demo-manager": str(self.plugin)},
        )
        self.addCleanup(
            setattr, verify.structure, "marketplace", verify.structure.marketplace
        )
        verify.structure.marketplace = (
            lambda root: {}
        )  # catalog structure is not under test here

    @staticmethod
    def write(path, **data):
        path.write_text(json.dumps(data))

    def catalog(self, name, display):
        self.write(
            self.market / "marketplace.json",
            plugins=[
                {"name": name, "displayName": display, "repository": REPO + ".git"}
            ],
        )

    def test_matching_entry_is_complete(self):
        self.catalog("demo-manager", "Demo Manager")
        self.assertTrue(
            verify.local_configuration(self.plugin, "plugin", TEXTS)["complete"]
        )

    def test_renamed_plugin_with_stale_catalog_name_names_the_catalog_as_the_place_to_fix(
        self,
    ):
        self.catalog("demo", "Demo Manager")
        result = verify.local_configuration(self.plugin, "plugin", TEXTS)
        self.assertFalse(result["complete"])
        self.assertIn(
            "the entry demo (Demo Manager) in the marketplace", result["findings"][0]
        )
        self.assertIn(
            "a plugin repository never owns the catalog", result["findings"][0]
        )

    def test_stale_display_name_is_reported(self):
        self.catalog("demo-manager", "Demo")
        self.assertFalse(
            verify.local_configuration(self.plugin, "plugin", TEXTS)["complete"]
        )

    def test_an_unexpected_error_of_the_mapping_check_is_no_finding(self):
        self.catalog("demo-manager", "Demo Manager")

        def unforeseen(root):
            raise KeyError("fictional")

        verify.structure.marketplace = (
            unforeseen  # the plugin branch reads the marketplace first
        )
        with self.assertRaises(KeyError):
            verify.local_configuration(self.plugin, "plugin", TEXTS)
        self.addCleanup(setattr, verify.structure, "plugin", verify.structure.plugin)
        verify.structure.plugin = (
            unforeseen  # the marketplace branch reads every checkout
        )
        self.write(
            self.market / ".local/marketplace.json",
            sources={"demo-manager": str(self.plugin)},
        )
        with self.assertRaises(KeyError):
            verify.local_configuration(self.market, "marketplace", TEXTS)

    def test_checkouts_that_are_no_mapping_are_a_coded_finding(self):
        self.catalog("demo-manager", "Demo Manager")
        self.write(self.market / ".local/marketplace.json", sources=["fictional"])
        result = verify.local_configuration(self.plugin, "plugin", TEXTS)
        self.assertEqual((False, 1), (result["complete"], len(result["findings"])))
        self.assertIn(
            "are not given as a list of plugin names with folders",
            result["findings"][0],
        )


if __name__ == "__main__":
    unittest.main()

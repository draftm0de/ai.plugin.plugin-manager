"""coding.md: the catalog sync of a marketplace judges every target first and writes all catalogs or none."""

import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "skills/_shared/templates/marketplace/sync"
CATALOGS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json")


class CatalogWrites(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for part in ("scripts", "skills/_shared"):
            shutil.copytree(
                TEMPLATE / part, self.root / part, ignore=shutil.ignore_patterns("__pycache__")
            )
        (self.root / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "fictional-market",
                    "displayName": "Fictional Market",
                    "owner": {"name": "Fixture"},
                    "plugins": [],
                }
            )
        )
        spec = importlib.util.spec_from_file_location(
            "fictional_catalog_script", self.root / "scripts/marketplace.py"
        )
        self.engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.engine)

    def fail_the_second_write(self):
        real, calls = os.replace, {"n": 0}

        def failing(source, destination):
            calls["n"] += 1
            if calls["n"] == 2:
                raise OSError("forced failure")
            return real(source, destination)

        with patch.object(self.engine.os, "replace", side_effect=failing):
            with self.assertRaises(ValueError) as caught:
                self.engine.sync()
        self.assertEqual(
            ("UNKNOWN", "none"), (caught.exception.code, caught.exception.facts["changed"])
        )

    def test_a_failed_second_write_leaves_both_catalogs_as_they_were(self):
        for relative in CATALOGS:
            (self.root / relative).parent.mkdir(parents=True)
            (self.root / relative).write_text('{"former": true}\n')
        self.fail_the_second_write()
        for relative in CATALOGS:
            self.assertEqual('{"former": true}\n', (self.root / relative).read_text())
            self.assertEqual(
                ["marketplace.json"], [p.name for p in (self.root / relative).parent.iterdir()]
            )

    def test_a_failed_second_write_removes_what_the_call_created(self):
        self.fail_the_second_write()
        self.assertFalse((self.root / ".claude-plugin").exists())
        self.assertFalse((self.root / ".agents").exists())

    def test_a_blocked_second_target_stops_before_the_first_write(self):
        for blocked, code in (
            (".agents/plugins/marketplace.json", "SOURCE_NOT_REGULAR"),
            (".agents", "LANGUAGE_PATH_CONFLICT"),
        ):
            with self.subTest(blocked=blocked):
                shutil.rmtree(self.root / ".agents", ignore_errors=True)
                if blocked.endswith(".json"):
                    (self.root / blocked).mkdir(parents=True)
                else:
                    (self.root / blocked).write_text("foreign")
                with self.assertRaises(ValueError) as caught:
                    self.engine.sync()
                self.assertEqual(code, caught.exception.code)
                self.assertFalse((self.root / ".claude-plugin").exists())


if __name__ == "__main__":
    unittest.main()

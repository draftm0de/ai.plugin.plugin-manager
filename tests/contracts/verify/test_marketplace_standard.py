"""R41: the delivered scope of a marketplace points only to files the marketplace receives."""

import json
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
TEMPLATES = ROOT / "skills/_shared/templates/marketplace"


class MarketplaceScopePointers(unittest.TestCase):
    def test_every_pointer_of_the_delivered_scope_names_a_synced_file(
        self,
    ):  # R41: each requirement points to the script and the test that cover it
        manifest = json.loads((ROOT / "skills/_shared/manifests/marketplace.sync.json").read_text())
        pointers = [
            line.split(": ", 1)[1].strip()
            for line in (TEMPLATES / "sync/SCOPE.md").read_text(encoding="utf-8").splitlines()
            if line.startswith(("Source: ", "Test: "))
        ]
        self.assertTrue(pointers)
        for pointer in pointers:
            with self.subTest(pointer=pointer):
                self.assertIn(pointer, manifest["files"])


if __name__ == "__main__":
    unittest.main()

"""The committed host metadata of this repository."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("plugin_build", ROOT / "scripts/plugin.py")
plugin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plugin)


class RepositoryMetadataTests(unittest.TestCase):
    def test_committed_metadata_has_no_version_and_matches_identity(self):
        self.assertTrue(plugin.repository_metadata(check=True)["valid"])
        self.assertNotIn("version", plugin.configuration()[0])


if __name__ == "__main__":
    unittest.main()

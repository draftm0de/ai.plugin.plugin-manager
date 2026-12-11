"""The committed host metadata of this repository."""

import unittest
from pathlib import Path

import metadata

ROOT = Path(__file__).resolve().parents[2]


class RepositoryMetadataTests(unittest.TestCase):
    def test_committed_metadata_has_no_version_and_matches_identity(self):
        self.assertTrue(metadata.repository_metadata(ROOT, check=True)["valid"])
        self.assertNotIn("version", metadata.configuration(ROOT))


if __name__ == "__main__":
    unittest.main()

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SPEC = importlib.util.spec_from_file_location("plugin_build", ROOT / "scripts/plugin.py")
plugin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plugin)


class RepositoryMetadataTests(unittest.TestCase):
    def test_committed_metadata_has_no_version_and_matches_identity(self):
        self.assertTrue(plugin.repository_metadata(check=True)["valid"])
        self.assertNotIn("version", plugin.configuration()[0])

    def test_sync_refuses_symlink_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ("skills", "assets"):
                shutil.copytree(ROOT / folder, root / folder)
            shutil.copy2(ROOT / "plugin.json", root / "plugin.json")
            outside = root / "outside"
            outside.mkdir()
            (root / ".claude-plugin").symlink_to(outside, target_is_directory=True)
            with (
                patch.object(plugin, "ROOT", root),
                self.assertRaisesRegex(ValueError, "SOURCE_PATH_UNSAFE"),
            ):
                plugin.repository_metadata()
            self.assertEqual([], list(outside.iterdir()))

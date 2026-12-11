import shutil
import tempfile
import unittest
from pathlib import Path

import metadata

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


class RepositorySyncTests(unittest.TestCase):
    def test_sync_refuses_symlink_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for folder in ("skills", "assets"):
                shutil.copytree(ROOT / folder, root / folder)
            shutil.copy2(ROOT / "plugin.json", root / "plugin.json")
            outside = root / "outside"
            outside.mkdir()
            (root / ".claude-plugin").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "SOURCE_PATH_UNSAFE"):
                metadata.repository_metadata(root)
            self.assertEqual([], list(outside.iterdir()))

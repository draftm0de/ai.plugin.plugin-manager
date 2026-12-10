"""What setup rolls out of skills/_plugins/plugin-manager/ensure equals the original, and its texts hold only what it uses."""

import json
import os
import re
import unittest
from pathlib import Path

from tests.support.ensure_fixture import FOLDER, RUNTIME

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "skills/setup/templates/sync"


def files_below(folder):
    """Relative paths of the files, without what Python and the file manager leave behind."""
    return sorted(
        p.relative_to(folder).as_posix()
        for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
    )


class CopiesTests(unittest.TestCase):
    def test_the_original_and_what_setup_rolls_out_hold_exactly_the_same_files(self):
        self.assertEqual(sorted(RUNTIME), files_below(TEMPLATES))
        self.assertEqual(
            sorted(RUNTIME), [FOLDER + "/" + name for name in files_below(ROOT / FOLDER)]
        )

    def test_every_copy_equals_its_original(self):
        for relative in RUNTIME:
            with self.subTest(file=relative):
                original, copy = ROOT / relative, TEMPLATES / relative
                hint = relative + " differs from its original: run make sync-templates"
                self.assertTrue(original.read_bytes() == copy.read_bytes(), hint)
                self.assertEqual(os.access(original, os.X_OK), os.access(copy, os.X_OK), relative)


class TextsTests(unittest.TestCase):
    def test_the_texts_hold_only_what_the_three_files_use(self):
        code = "".join(
            (ROOT / relative).read_text(encoding="utf-8")
            for relative in RUNTIME
            if relative.endswith(".py")
        )
        used = set(re.findall(r"""[Ff]ailure\(\s*["']([A-Z_]+)["']""", code))
        for language in ("de", "en"):
            path = ROOT / FOLDER / "texts" / (language + ".json")
            texts = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual({"layout", "failures"}, set(texts))
            self.assertEqual(used, set(texts["failures"]))


if __name__ == "__main__":
    unittest.main()

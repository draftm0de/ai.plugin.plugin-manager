"""What setup rolls out: the modules equal their originals, their texts hold only what they use, and the rules."""

import json
import os
import re
import unittest
from pathlib import Path

from tests.support.ensure_fixture import FOLDER, MESSAGES, MODULES, RULES, RUNTIME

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
        self.assertEqual(sorted([*RULES, *RUNTIME]), files_below(TEMPLATES))
        self.assertEqual(
            sorted(RUNTIME), [MODULES + "/" + name for name in files_below(ROOT / MODULES)]
        )

    def test_every_copy_equals_its_original(self):
        for relative in RUNTIME:
            with self.subTest(file=relative):
                original, copy = ROOT / relative, TEMPLATES / relative
                hint = relative + " differs from its original: run make sync-templates"
                self.assertTrue(original.read_bytes() == copy.read_bytes(), hint)
                self.assertEqual(os.access(original, os.X_OK), os.access(copy, os.X_OK), relative)


class TextsTests(unittest.TestCase):
    def test_the_texts_of_each_module_hold_only_what_its_files_use(self):
        for folder, sections in ((FOLDER, {"failures"}), (MESSAGES, {"layout", "failures"})):
            code = "".join(
                (ROOT / relative).read_text(encoding="utf-8")
                for relative in RUNTIME
                if relative.startswith(folder + "/") and relative.endswith(".py")
            )
            used = set(re.findall(r"""[Ff]ailure\(\s*["']([A-Z_]+)["']""", code))
            for language in ("de", "en"):
                with self.subTest(module=folder, language=language):
                    path = ROOT / folder / "texts" / (language + ".json")
                    texts = json.loads(path.read_text(encoding="utf-8"))
                    self.assertEqual(sections, set(texts))
                    self.assertEqual(used, set(texts["failures"]))


class ModuleTests(unittest.TestCase):
    def test_messages_does_not_depend_on_ensure(self):
        code = (ROOT / MESSAGES / "base.py").read_text(encoding="utf-8")
        for name in ("runtime_context", "import ensure", "from ensure"):
            self.assertNotIn(name, code)

    def test_every_module_has_a_readme_of_three_parts(self):
        for folder in (FOLDER, MESSAGES):
            readme = (ROOT / folder / "README.md").read_text(encoding="utf-8")
            self.assertEqual(
                ["Purpose", "Usage", "Limits"],
                re.findall(r"^## (.+)$", readme, re.M),
                folder,
            )

    def test_every_file_the_rules_point_to_is_rolled_out(self):
        for rule in RULES:
            text = (TEMPLATES / rule).read_text(encoding="utf-8")
            for named in re.findall(r"`(skills/_plugins/[^`]+)`", text):
                self.assertIn(named, RUNTIME, rule)


if __name__ == "__main__":
    unittest.main()

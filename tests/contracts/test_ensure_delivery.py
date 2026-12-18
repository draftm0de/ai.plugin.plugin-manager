"""What setup rolls out: modules, make.mk and tools equal their originals, their texts hold only what they use, and the
rules."""

import json
import os
import re
import runpy
import unittest
from pathlib import Path

from tests.support.ensure_fixture import (
    FOLDER,
    LOCAL_ONLY,
    MAKE_FILE,
    MESSAGES,
    MODULE_RULE,
    MODULES,
    PROVISIONING_FILES,
    RULES,
    RUNTIME,
    STANDARD,
    TOOLS,
    TOOLS_FOLDER,
)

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
    def test_exact_local_and_delivered_inventories(self):
        self.assertEqual(
            sorted([*RULES, MODULE_RULE, *RUNTIME, STANDARD, MAKE_FILE, *TOOLS]),
            files_below(TEMPLATES),
        )
        self.assertEqual(
            sorted((*RUNTIME, *LOCAL_ONLY, *PROVISIONING_FILES)),
            [MODULES + "/" + name for name in files_below(ROOT / MODULES)],
        )

    def test_every_copy_equals_its_original(self):
        for relative in RUNTIME:
            with self.subTest(file=relative):
                original, copy = ROOT / relative, TEMPLATES / relative
                hint = relative + " differs from its original: run make sync-templates"
                self.assertTrue(original.read_bytes() == copy.read_bytes(), hint)
                self.assertEqual(os.access(original, os.X_OK), os.access(copy, os.X_OK), relative)

    def test_every_copy_is_what_sync_templates_writes(self):
        expected = runpy.run_path(str(ROOT / "scripts/sync_templates.py"))["expected"]()
        for relative, content in expected.items():
            with self.subTest(file=relative):
                hint = relative + " is outdated: run make sync-templates"
                self.assertTrue((ROOT / relative).read_bytes() == content, hint)
        self.assertEqual(
            list(TOOLS),
            [TOOLS_FOLDER + "/" + name for name in files_below(ROOT / TOOLS_FOLDER)],
        )


class MarketplaceTemplatesTests(unittest.TestCase):
    def test_a_marketplace_gets_make_files_and_tools_only(self):
        found = files_below(ROOT / "skills/setup/templates/marketplace")
        tools = "sync/" + TOOLS_FOLDER + "/"
        self.assertEqual(
            ["section/Makefile", "seed/Makefile", "sync/" + MAKE_FILE],
            [name for name in found if not name.startswith(tools)],
        )

    def test_every_tool_the_targets_run_is_rolled_out(self):
        base = ROOT / "skills/setup/templates/marketplace/sync"
        text = (base / MAKE_FILE).read_text(encoding="utf-8")
        named = re.findall(r"\$\(PLUGIN_MANAGER_TOOLS\)/(\S+)", text)
        self.assertTrue(named)
        for name in named:
            self.assertTrue((base / TOOLS_FOLDER / name).is_file(), name)


class MakeFileTests(unittest.TestCase):
    def test_every_target_is_named_after_the_plugin_and_shared_targets_have_no_recipe(
        self,
    ):
        text = (TEMPLATES / MAKE_FILE).read_text(encoding="utf-8")
        shared = {"sync", "check", "verify"}
        rules = re.findall(r"^([a-z][\w-]*):(?![=])(.*)\n((?:\t.*\n)*)", text, re.MULTILINE)
        self.assertEqual(
            shared | {name + "-plugin-manager" for name in shared},
            {name for name, *_ in rules},
        )
        for name, prerequisites, recipe in rules:
            if name in shared:
                self.assertEqual((name + "-plugin-manager", ""), (prerequisites.strip(), recipe))
            else:
                self.assertTrue(recipe, name)

    def test_every_tool_the_targets_run_is_rolled_out(self):
        text = (TEMPLATES / MAKE_FILE).read_text(encoding="utf-8")
        for named in re.findall(r"\$\(PLUGIN_MANAGER_TOOLS\)/(\S+)", text):
            self.assertIn(TOOLS_FOLDER + "/" + named, TOOLS)


class TextsTests(unittest.TestCase):
    def test_the_texts_of_each_module_hold_only_what_its_files_use(self):
        for folder, sections in (
            (FOLDER, {"failures"}),
            (MESSAGES, {"layout", "failures"}),
        ):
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
                re.findall(r"^## (.+)$", readme, re.MULTILINE),
                folder,
            )

    def test_every_file_the_rules_point_to_is_rolled_out(self):
        for rule in (*RULES, MODULE_RULE):
            text = (TEMPLATES / rule).read_text(encoding="utf-8")
            for named in re.findall(r"`(skills/_plugins/[^`]+)`", text):
                self.assertIn(named, RUNTIME, rule)


if __name__ == "__main__":
    unittest.main()

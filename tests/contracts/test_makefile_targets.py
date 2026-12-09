"""R43: the managed Makefiles of both kinds define the same core targets and only the kind-specific extra ones."""

import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
TEMPLATES = ROOT / "skills/_shared/templates"


def read(kind):
    return (TEMPLATES / kind / "sync/Makefile").read_text(encoding="utf-8")


def targets(text):
    return set(re.findall(r"^([A-Za-z][A-Za-z0-9_-]*)\s*:(?!=)", text, re.M))


class MakefileTargetContracts(unittest.TestCase):
    def test_both_kinds_include_custom_mk_and_define_the_core_targets(self):
        for kind in ("plugin", "marketplace"):
            with self.subTest(kind=kind):
                self.assertRegex(read(kind), r"(?m)^-include CUSTOM\.mk$")
                self.assertLessEqual({"sync", "check", "test", "verify"}, targets(read(kind)))

    def test_a_plugin_has_the_model_and_hook_targets_and_no_local_installation(self):
        found = targets(read("plugin"))
        self.assertLessEqual({"test-behavior", "install-hooks", "build-skeleton-hashes"}, found)
        self.assertNotIn("install-local", found)

    def test_a_marketplace_has_the_local_installation_and_none_of_the_plugin_only_targets(
        self,
    ):  # R43
        found = targets(read("marketplace"))
        self.assertIn("install-local", found)
        self.assertEqual(set(), {"test-behavior", "install-hooks", "build-skeleton-hashes"} & found)

    def test_the_quality_targets_exist_in_both_kinds_and_no_core_target_depends_on_them(
        self,
    ):  # R43
        for kind in ("plugin", "marketplace"):
            makefile = read(kind)
            with self.subTest(kind=kind):
                self.assertLessEqual({"lint", "ruff", "quality", "quality-fix"}, targets(makefile))
                for core in ("sync", "check", "test", "verify"):
                    found = re.search(r"(?ms)^" + core + r":([^\n]*)\n((?:\t[^\n]*\n)*)", makefile)
                    self.assertIsNotNone(found, core)
                    self.assertNotRegex(
                        found.group(1) + found.group(2), r"\b(lint|ruff|quality|RUFF)\b"
                    )

    def test_the_model_target_passes_the_chosen_cli_and_defaults_to_claude(self):  # R31
        makefile = read("plugin")
        self.assertRegex(makefile, r"(?m)^CLI \?= claude$")
        self.assertRegex(
            makefile,
            r"(?m)^test-behavior:\n\t\$\(PYTHON\) -B tests/behavior/run_cases\.py --cli \$\(CLI\)$",
        )

    def test_make_test_verify_ci_and_hooks_never_start_a_model(self):  # R31, R57
        plugin = TEMPLATES / "plugin/sync"
        makefile = read("plugin")

        def recipe(name):
            found = re.search(r"(?ms)^" + name + r":[^\n]*\n((?:\t[^\n]*\n)*)", makefile)
            self.assertIsNotNone(found, name)
            return found.group(1)

        sources = {"make " + name: recipe(name) for name in ("sync", "check", "test", "verify")}
        sources.update(
            {
                str(path.relative_to(plugin)): path.read_text(encoding="utf-8")
                for folder in ("githooks", ".github/workflows")
                for path in sorted((plugin / folder).rglob("*"))
                if path.is_file()
            }
        )
        sources["scripts/run_tests.py"] = (plugin / "scripts/run_tests.py").read_text(
            encoding="utf-8"
        )
        for name, text in sources.items():
            for word in ("test-behavior", "tests/behavior", "run_cases", "model_call", "--cli"):
                with self.subTest(source=name, word=word):
                    self.assertNotIn(word, text)

    def test_a_marketplace_has_the_local_installation(self):
        self.assertIn("install-local", targets(read("marketplace")))

    def test_every_python_call_of_the_own_targets_runs_with_dash_b(
        self,
    ):  # coding.md: run scripts with python3 -B
        text = (ROOT / "CUSTOM.mk").read_text(encoding="utf-8")
        calls = re.findall(r"\$\(PYTHON\)[^\n]*", text)
        self.assertTrue(calls)
        for call in calls:
            with self.subTest(call=call[:60]):
                self.assertRegex(call, r"^\$\(PYTHON\) -B ")


if __name__ == "__main__":
    unittest.main()

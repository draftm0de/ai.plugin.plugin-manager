"""R48: the generated development pages name every command, variable and CI step of their kind."""

import re
import unittest
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[3] / "skills/_shared/templates"


class DevelopmentPage(unittest.TestCase):
    def test_every_make_target_variable_and_ci_step_is_described(self):
        for kind in ("plugin", "marketplace"):
            makefile = (TEMPLATES / kind / "sync/Makefile").read_text(encoding="utf-8")
            targets = re.search(r"^\.PHONY: (.+)$", makefile, re.M).group(1).split()
            variables = set(re.findall(r"^(\w+) \?=", makefile, re.M)) - {"PYTHON"}
            variables |= set(re.findall(r"\$\(filter 1,\$\((\w+)\)\)", makefile))
            workflow = (TEMPLATES / kind / "sync/.github/workflows/dm-verify.yml").read_text(
                encoding="utf-8"
            )
            steps = re.findall(r"^\s*- run: (.+)$", workflow, re.M)
            self.assertTrue(targets and variables and steps)
            for language in ("de", "en"):
                page = (
                    TEMPLATES / "documentation" / kind / "docs" / language / "development.md"
                ).read_text(encoding="utf-8")
                with self.subTest(kind=kind, language=language):
                    self.assertEqual([], [t for t in targets if f"| `make {t}` |" not in page])
                    self.assertEqual(
                        [], [v for v in sorted(variables) if not re.search("`" + v + "[=`]", page)]
                    )
                    self.assertEqual([], [s for s in steps if f"| `{s}` |" not in page])
                    self.assertEqual(
                        len(steps), len(re.findall(r"^\| `python3 ", page, re.M))
                    )  # no step that CI no longer runs

    def test_the_page_names_nothing_the_makefile_or_ci_no_longer_has_and_says_where_own_work_belongs(
        self,
    ):  # R48
        for kind in ("plugin", "marketplace"):
            makefile = (TEMPLATES / kind / "sync/Makefile").read_text(encoding="utf-8")
            targets = set(re.search(r"^\.PHONY: (.+)$", makefile, re.M).group(1).split())
            variables = set(re.findall(r"^(\w+) \?=", makefile, re.M)) | set(
                re.findall(r"\$\(filter 1,\$\((\w+)\)\)", makefile)
            )
            workflow = (TEMPLATES / kind / "sync/.github/workflows/dm-verify.yml").read_text(
                encoding="utf-8"
            )
            steps = set(re.findall(r"^\s*- run: (.+)$", workflow, re.M))
            for language in ("de", "en"):
                page = (
                    TEMPLATES / "documentation" / kind / "docs" / language / "development.md"
                ).read_text(encoding="utf-8")
                with self.subTest(kind=kind, language=language):
                    rows = re.findall(r"^\| `make (\S+)` \|(.*)$", page, re.M)
                    self.assertTrue(rows)
                    self.assertEqual(
                        [], [name for name, _ in rows if name not in targets]
                    )  # a removed target
                    named = {v for _, cells in rows for v in re.findall(r"`([A-Z][A-Z_]*)=", cells)}
                    self.assertTrue(named)
                    self.assertEqual([], sorted(named - variables))  # a removed variable
                    self.assertEqual(
                        [],
                        [
                            s
                            for s in re.findall(r"^\| `(python3 [^`]+)` \|", page, re.M)
                            if s not in steps
                        ],
                    )  # a removed step
                    commands = page.split("\n## ")[4]  # the section on the make commands
                    ci = page.split("\n## ")[5]  # the section on CI
                    self.assertIn(
                        "`CUSTOM.mk`", commands
                    )  # own commands belong there and are not listed
                    self.assertIn(
                        "`.github/workflows/`", ci.split("| ", 1)[0] + ci.rsplit("|", 1)[-1]
                    )  # own steps belong in another file

    def test_every_call_a_generated_page_names_has_both_host_forms(self):  # R58
        pages = sorted((TEMPLATES / "documentation").glob("*/docs/*/*.md"))
        self.assertTrue(pages)
        for page in pages:
            text = page.read_text(encoding="utf-8")
            for call in re.finditer(r"`/plugin-manager:(\w+)`", text):
                both = " (in Codex: `$plugin-manager:%s`)" % call[1]
                self.assertTrue(
                    text[call.end() :].startswith(both),
                    "%s: %s" % (page.relative_to(TEMPLATES), call[0]),
                )


if __name__ == "__main__":
    unittest.main()

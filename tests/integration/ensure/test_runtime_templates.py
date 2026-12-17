"""setup rolls out the modules in skills/_plugins/plugin-manager. A plugin that holds nothing but them,
a plugin.json and a skill with templates runs ensure without the Plugin Manager."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ensure_copy
from tests.support.ensure_fixture import FOLDER, MODULES, RUNTIME

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
ENSURE = FOLDER + "/ensure.py"
HEADLINE = {
    "de": ("konnte nicht abgeschlossen werden, weil", "Es wurde nichts geändert."),
    "en": ("could not be completed, because", "Nothing was changed."),
}


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class ForeignPluginTests(unittest.TestCase):
    """The foreign plugin gets the folder ensure the way a person does: from setup. Everything after that runs only
    what lies in the foreign plugin."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.plugin, self.repo = self.base / "plugin", self.base / "repo"
        self.plugin.mkdir()
        self.repo.mkdir()
        write(self.plugin, "plugin.json", json.dumps({"name": "foreign-plugin"}))
        write(self.plugin, "skills/work/SKILL.md", "# work\n")
        self.setup_script = ensure_copy.install(self)
        self.run_ensure(
            self.setup_script,
            "--skill",
            "setup",
            "--target",
            str(self.plugin),
            "--only",
            MODULES,
            "--module",
            "ensure",
            "--apply",
        )
        write(
            self.plugin,
            "skills/work/templates/seed/docs/start.md",
            "Made by {plugin}.\n",
        )

    def run_ensure(self, script, *arguments):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(script), *arguments],
            capture_output=True,
            encoding="utf-8",
            cwd=self.base,
            check=False,
        )
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def foreign(self, *extra, skill="work", target=None, language="en", variant=None, modules=()):
        extra = (*extra, "--variant", variant) if variant else extra
        for module in modules:
            extra = (*extra, "--module", module)
        return subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(self.plugin / ENSURE),
                "--skill",
                skill,
                "--target",
                str(target or self.repo),
                "--message-language",
                language,
                *extra,
            ],
            capture_output=True,
            encoding="utf-8",
            cwd=self.base,
            check=False,
        )

    def test_the_plugin_has_no_folder_shared(self):
        self.assertFalse((self.plugin / "skills/_shared").exists())

    def test_what_a_plugin_gets_from_another_one_is_no_skill(self):
        self.assertEqual([], list((self.plugin / "skills/_plugins").rglob("SKILL.md")))
        check = ROOT / "skills/_shared/scripts/verify/structure.py"
        write(
            self.plugin,
            "skills/work/SKILL.md",
            "---\nname: work\ndescription: Works.\n---\n",
        )
        manifest = {
            "name": "foreign-plugin",
            "description": "A foreign plugin.",
            "repository": "https://github.com/example/foreign-plugin",
        }
        write(self.plugin, "plugin.json", json.dumps(manifest))
        write(self.plugin, ".claude-plugin/plugin.json", json.dumps(manifest))
        result = subprocess.run(
            [sys.executable, "-B", str(check), "--source", str(self.plugin)],
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(1, json.loads(result.stdout)["skills"])

    def test_the_plugin_holds_only_the_modules_its_manifest_and_its_skill(self):
        found = sorted(
            p.relative_to(self.plugin).as_posix() for p in self.plugin.rglob("*") if p.is_file()
        )
        own = [
            "plugin.json",
            "skills/work/SKILL.md",
            "skills/work/templates/seed/docs/start.md",
        ]
        self.assertEqual(sorted([*RUNTIME, *own]), found)

    def test_preview_writes_nothing_and_apply_writes(self):
        preview = self.foreign()
        self.assertEqual(
            (0, "create docs/start.md\n", ""),
            (preview.returncode, preview.stdout, preview.stderr),
        )
        self.assertEqual([], list(self.repo.iterdir()))
        applied = self.foreign("--apply")
        self.assertEqual(
            (0, "create docs/start.md\n", ""),
            (applied.returncode, applied.stdout, applied.stderr),
        )
        self.assertEqual("Made by foreign-plugin.\n", (self.repo / "docs/start.md").read_text())
        self.assertEqual("", self.foreign().stdout)

    def test_an_own_text_is_added_without_touching_ensure(self):
        for language, wording in (("de", "Bitte warte"), ("en", "Please wait")):
            entry = {"ENSURE_TARGET_MISSING": {"cause": "x {path}", "fix": wording}}
            write(
                self.plugin,
                f"skills/_shared/messages/plugin/{language}.json",
                json.dumps({"failures": entry}),
            )
            result = self.foreign(target=self.base / "absent", language=language)
            self.assertIn(wording + ".", result.stderr)
        self.assertEqual(
            [],
            self.run_ensure(
                self.setup_script,
                "--skill",
                "setup",
                "--target",
                str(self.plugin),
                "--only",
                MODULES,
            ),
        )

    def test_the_example_of_the_messages_readme_runs_in_the_plugin(self):
        readme = (self.plugin / MODULES / "messages/README.md").read_text(encoding="utf-8")
        entry = re.search(r"```json\n(.*?)```", readme, re.DOTALL).group(1)
        code = re.search(r"```python\n(.*?)```", readme, re.DOTALL).group(1)
        for language in ("de", "en"):
            write(self.plugin, f"skills/_shared/messages/plugin/{language}.json", entry)
        script = write(self.plugin, "skills/work/scripts/size.py", code.replace("<skill>", "work"))
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(script),
                "--file",
                str(self.base / "absent"),
            ],
            capture_output=True,
            encoding="utf-8",
            cwd=self.base,
            check=False,
        )
        self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
        self.assertIn("because there is no file at ", result.stderr)
        self.assertIn("Nothing was changed.", result.stderr)
        self.assertIn("/foreign-plugin:work", result.stderr)

    def test_a_variant_brings_its_own_templates_and_no_others(self):
        write(
            self.plugin,
            "skills/work/templates/other/seed/other.md",
            "Made by {plugin}.\n",
        )
        write(self.plugin, "skills/_shared/templates/seed/shared.md", "shared\n")
        self.assertEqual(
            ["create docs/start.md", "create shared.md"],
            sorted(self.foreign().stdout.splitlines()),
        )
        self.assertEqual("create other.md\n", self.foreign("--apply", variant="other").stdout)
        self.assertEqual(["other.md"], [path.name for path in self.repo.iterdir()])

    def test_without_a_skill_of_the_plugin_no_call_is_named(self):
        target = ["--target", str(self.repo)]
        for case, arguments in (
            ("no --skill", target),
            ("--skill without a value", [*target, "--skill"]),
            ("not a skill name", [*target, "--skill", "../work"]),
            ("no such skill", [*target, "--skill", "absent"]),
        ):
            for language, (headline, _) in HEADLINE.items():
                with self.subTest(case=case, language=language):
                    result = subprocess.run(
                        [
                            sys.executable,
                            "-I",
                            "-B",
                            str(self.plugin / ENSURE),
                            "--message-language",
                            language,
                            *arguments,
                        ],
                        capture_output=True,
                        encoding="utf-8",
                        cwd=self.base,
                        check=False,
                    )
                    self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
                    self.assertIn(headline, result.stderr)
                    self.assertNotIn("foreign-plugin:", result.stderr)  # neither / nor $
                    self.assertNotIn("{", result.stderr)

    def assert_message(self, code, **call):
        """The finished message of `code` in both languages, with and without --apply."""
        for language, (headline, unchanged) in HEADLINE.items():
            texts = self.plugin / FOLDER / "texts" / (language + ".json")
            entry = json.loads(texts.read_text(encoding="utf-8"))["failures"][code]
            for extra in ((), ("--apply",)):
                if code == "ENSURE_WRITE_FAILED" and not extra:
                    continue  # without --apply nothing is written, so no write can fail
                with self.subTest(code=code, language=language, apply=bool(extra)):
                    result = self.foreign(*extra, language=language, **call)
                    self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
                    self.assertIn(headline, result.stderr)
                    self.assertIn(unchanged, result.stderr)
                    for part in (*re.split(r"\{\w+\}", entry["cause"]), entry["fix"]):
                        self.assertIn(part, result.stderr)
                    if "skill" in call:  # there is no such skill, so there is no call to name
                        self.assertNotIn("foreign-plugin:", result.stderr)
                    else:
                        self.assertIn("/foreign-plugin:work", result.stderr)
                    self.assertNotIn("{", result.stderr)

    def case_skill_missing(self):
        return {"skill": "absent"}

    def case_variant_missing(self):
        return {"variant": "absent"}

    def case_module_unavailable(self):
        return {"modules": ("messages",)}  # the templates of this plugin hold no module

    def case_target_missing(self):
        return {"target": self.base / "absent"}

    def case_own_installation(self):
        return {"target": self.plugin}

    def case_link(self):
        (self.repo / "docs").symlink_to(self.base)
        return {}

    def case_not_a_file(self):
        (self.repo / "docs/start.md").mkdir(parents=True)
        return {}

    def case_markers(self):
        write(self.plugin, "skills/work/templates/section/AGENTS.md", "new\n")
        write(self.repo, "AGENTS.md", "<!-- plugin:foreign-plugin -->\n")
        return {}

    def case_conflict(self):
        write(self.plugin, "skills/work/templates/sync/docs/start.md", "other\n")
        return {}

    def case_write_failed(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root may write into a folder without write permission")
        folder = self.repo / "docs"
        folder.mkdir()
        folder.chmod(0o555)
        self.addCleanup(folder.chmod, 0o755)
        return {}

    def test_the_copy_refuses_a_module_because_only_the_plugin_manager_holds_the_templates(self):
        before = sorted(p.relative_to(self.base).as_posix() for p in self.base.rglob("*"))
        for modules in (("messages",), ("ensure",), ("messages", "ensure")):
            for extra in ((), ("--apply",)):
                with self.subTest(modules=modules, apply=bool(extra)):
                    result = self.foreign(*extra, modules=modules)
                    self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
                    self.assertIn("holds no copy of the module " + modules[0], result.stderr)
                    self.assertIn("Nothing was changed.", result.stderr)
                    self.assertEqual(
                        before,
                        sorted(p.relative_to(self.base).as_posix() for p in self.base.rglob("*")),
                    )
        self.assertEqual("create docs/start.md\n", self.foreign().stdout)  # as before without it

    def test_every_message_of_ensure_in_both_languages(self):
        source = (self.plugin / ENSURE).read_text(encoding="utf-8")
        codes = sorted(set(re.findall(r'failure\("(ENSURE_[A-Z_]+)"', source)))
        self.assertTrue(codes)
        for code in codes:
            self.setUp()  # a fresh plugin and repository for every case
            self.assert_message(code, **getattr(self, "case_" + code[len("ENSURE_") :].lower())())


if __name__ == "__main__":
    unittest.main()

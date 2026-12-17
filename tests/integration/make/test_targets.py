"""make.mk and its tools in a plugin repository that has nothing but what setup rolls out."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ensure_copy
from tests.support.make_binary import find_make

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
MAKE = find_make()
MANIFEST = {
    "name": "demo-plugin",
    "description": "A fictional plugin.",
    "repository": "https://github.com/example/demo-plugin",
}


@unittest.skipUnless(MAKE, "needs make")
class MakeTargetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "repo"
        self.repo.mkdir()
        self.write("plugin.json", json.dumps(MANIFEST))
        self.write("skills/work/SKILL.md", "---\nname: work\ndescription: Works.\n---\n")

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def setup_rollout(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ensure_copy.install(self)),
                "--skill",
                "setup",
                "--target",
                str(self.repo),
                "--apply",
            ],
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def make(self, *targets):
        return subprocess.run(
            [MAKE, "--no-print-directory", "PYTHON=" + sys.executable, *targets],
            cwd=self.repo,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )

    def passes(self, *targets):
        result = self.make(*targets)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return result

    def test_sync_check_and_verify_run_with_nothing_but_the_rolled_out_files(self):
        self.setup_rollout()
        stale = self.make("check")
        self.assertNotEqual(0, stale.returncode)
        self.assertIn("The check action could not be completed", stale.stderr)
        self.assertIn("make sync", stale.stderr)
        self.passes("sync")
        self.passes("check", "verify")

    def test_a_shared_target_runs_what_the_repository_and_other_plugins_attach(self):
        self.write("Makefile", "check: check-demo\ncheck-demo:\n\t@echo own check\n")
        self.write(
            ".plugins/other/make.mk",
            "check: check-other\ncheck-other:\n\t@echo other\n",
        )
        self.assertIn("section Makefile", self.setup_rollout())
        self.passes("sync")
        output = self.passes("check").stdout
        for expected in ("own check", "other", '"valid": true'):
            self.assertIn(expected, output)

    def files(self):
        return {
            p.relative_to(self.repo).as_posix(): p.read_bytes()
            for p in self.repo.rglob("*")
            if p.is_file()
        }

    def test_make_without_a_target_in_a_new_makefile_only_names_the_targets(self):
        self.setup_rollout()
        before = self.files()  # the metadata is missing, so sync would write it
        output = self.passes().stdout
        self.assertEqual(before, self.files())
        self.assertEqual(
            ["Targets, run with make <target>:", "  check", "  sync", "  verify"],
            output.splitlines(),
        )

    def test_the_default_target_stays_that_of_the_repository_wherever_the_include_stands(
        self,
    ):
        self.setup_rollout()
        include = "-include .plugins/*/make.mk\n"
        own = "mine:\n\t@echo mine\n"
        for case, makefile in (
            ("include first", include + own),
            ("include last", own + include),
            (
                "include between",
                "FLAG := 1\n" + include + own + "other:\n\t@echo other\n",
            ),
            (
                "default named",
                ".DEFAULT_GOAL := mine\nother:\n\t@echo other\n" + include + own,
            ),
        ):
            with self.subTest(case=case):
                self.write("Makefile", makefile)
                self.assertEqual("mine\n", self.passes().stdout)

    def test_make_without_a_target_writes_nothing_when_the_repository_has_no_target(
        self,
    ):
        self.setup_rollout()
        self.write("Makefile", "-include .plugins/*/make.mk\n")
        before = self.files()
        self.assertIn("No targets", self.make().stderr)
        self.assertEqual(before, self.files())

    def test_an_own_recipe_of_a_shared_target_runs_along_with_that_of_the_plugin(self):
        for own in (
            "check:\n\t@echo own check\n",
            "check: ; @echo own check\n",
            "lint check: \\\n  prepare\n# why\n\n\t@echo own check\nprepare:\n",
        ):
            with self.subTest(makefile=own):
                self.write("Makefile", own)
                self.assertIn("section Makefile", self.setup_rollout())
                self.passes("sync")
                result = self.passes("check")
                self.assertIn("own check", result.stdout)
                self.assertIn('"valid": true', result.stdout)
                self.assertEqual("", result.stderr)  # make overrides no recipe

    def conflicts(self, own, targets):
        self.write("Makefile", own)
        self.assertIn("conflict Makefile " + targets, self.setup_rollout())
        self.assertEqual(own, (self.repo / "Makefile").read_text())

    def test_an_own_recipe_of_a_target_of_a_plugin_is_a_conflict(self):
        for own in (
            "check-plugin-manager:\n\t@echo mine\n",
            "check-plugin-manager: ; @echo mine\n",
            "lint check-plugin-manager: \\\n  prepare\n# why\n\n\t@echo mine\n",
        ):
            with self.subTest(makefile=own):
                self.conflicts(own, "check-plugin-manager")

    def test_a_double_colon_rule_is_a_conflict(self):
        for own, target in (
            ("check::\n\t@echo mine\n", "check"),
            ("check:: prepare\nprepare:\n", "check"),
            ("check-plugin-manager::\n\t@echo mine\n", "check-plugin-manager"),
        ):
            with self.subTest(makefile=own):
                self.conflicts(own, target)

    def test_every_conflicting_target_is_named_also_one_of_another_plugin(self):
        self.write(".plugins/other/make.mk", "local-setup: local-setup-other\n")
        self.conflicts(
            "verify::\n\ttrue\nsync-plugin-manager:\n\ttrue\nlocal-setup-other:\n\ttrue\n",
            "local-setup-other, sync-plugin-manager, verify",
        )

    def test_what_is_no_own_recipe_is_no_conflict(self):
        own = (
            ".PHONY: check\ncheck: check-demo\ncheck-plugin-manager: prepare\n"
            "verify ::= yes\ncheckout::\n\ttrue\n"
        )
        self.write("Makefile", own)
        self.assertIn("section Makefile", self.setup_rollout())
        self.assertEqual(
            own
            + "\n# plugin:plugin-manager\n-include .plugins/*/make.mk\n# /plugin:plugin-manager\n",
            (self.repo / "Makefile").read_text(),
        )

    def test_a_makefile_that_has_the_include_already_stays(self):
        own = "-include .plugins/*/make.mk\n"
        self.write("Makefile", own)
        self.assertEqual([], [line for line in self.setup_rollout() if "Makefile" in line])
        self.assertEqual(own, (self.repo / "Makefile").read_text())


if __name__ == "__main__":
    unittest.main()

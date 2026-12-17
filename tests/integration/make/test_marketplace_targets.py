"""make.mk and its tools in a marketplace that has nothing but what setup rolls out."""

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
HOME = ".plugins/plugin-manager/"


@unittest.skipUnless(MAKE, "needs make")
class MarketplaceTargetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.repo, self.plugin = base / "market", base / "demo-plugin"
        repository = "https://github.com/example/demo-plugin"
        entry = {
            "name": "demo-plugin",
            "displayName": "Demo",
            "description": "A fictional plugin.",
            "repository": repository + ".git",
        }
        config = {
            "name": "demo-market",
            "displayName": "Demo Market",
            "owner": {"name": "Fixture"},
            "plugins": [entry],
        }
        manifest = {
            "name": "demo-plugin",
            "description": "A fictional plugin.",
            "repository": repository,
        }
        self.write(self.repo / "marketplace.json", json.dumps(config))
        self.write(
            self.repo / ".local/marketplace.json",
            json.dumps({"sources": {"demo-plugin": "../demo-plugin"}}),
        )
        self.write(self.plugin / "plugin.json", json.dumps(manifest))
        self.write(
            self.plugin / "skills/work/SKILL.md",
            "---\nname: work\ndescription: Works.\n---\n",
        )

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def setup_rollout(self, *extra):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ensure_copy.install(self)),
                "--skill",
                "setup",
                "--variant",
                "marketplace",
                "--target",
                str(self.repo),
                *extra,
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

    def files(self):
        return {
            p.relative_to(self.repo).as_posix(): p.read_bytes()
            for p in self.repo.rglob("*")
            if p.is_file()
        }

    def test_a_marketplace_gets_targets_and_tools_and_nothing_for_skills(self):
        before = set(self.files())
        self.setup_rollout("--apply")
        added = set(self.files()) - before
        self.assertIn("Makefile", added)
        self.assertEqual(
            [],
            [n for n in added - {"Makefile"} if n != HOME + "make.mk" and "/tools/" not in n],
        )
        self.assertEqual([], self.setup_rollout())

    def test_every_target_runs_with_nothing_but_the_rolled_out_files(self):
        self.setup_rollout("--apply")
        stale = self.make("check")
        self.assertNotEqual(0, stale.returncode)
        self.assertIn("The check action could not be completed", stale.stderr)
        self.assertIn("make sync", stale.stderr)
        self.passes("sync")
        self.passes("check", "verify")
        for host in ("claude", "codex"):
            self.passes("install-local", "DRY_RUN=1", "TARGET=" + host)
            package = self.repo / "dist/local-development" / (host + "-marketplace")
            self.assertTrue((package / "plugins/demo-plugin/skills/work/SKILL.md").is_file())

    def test_a_failure_of_install_local_is_a_finished_message(self):
        self.setup_rollout("--apply")
        (self.repo / ".local/marketplace.json").unlink()
        result = self.make("install-local", "DRY_RUN=1")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("no local folder is recorded for the plugin demo-plugin", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_make_without_a_target_only_names_the_targets(self):
        self.setup_rollout("--apply")
        before = self.files()  # the catalogs are missing, so sync would write them
        output = self.passes().stdout
        self.assertEqual(before, self.files())
        self.assertEqual(
            [
                "Targets, run with make <target>:",
                "  check",
                "  install-local",
                "  sync",
                "  verify",
            ],
            output.splitlines(),
        )

    def test_own_recipes_of_shared_targets_run_along_with_those_of_the_plugin(self):
        targets = ("sync", "check", "verify", "install-local")
        own = "".join(f"{name}:\n\t@echo own {name}\n" for name in targets)
        self.write(self.repo / "Makefile", own)
        self.assertIn("section Makefile", self.setup_rollout("--apply"))
        for name in targets:
            with self.subTest(target=name):
                result = self.passes(name, "DRY_RUN=1")
                self.assertIn("own " + name, result.stdout)
                self.assertIn(".plugins/plugin-manager/tools/", result.stdout)

    def test_what_make_cannot_combine_is_named_and_the_makefile_stays(self):
        own = "check::\n\ttrue\ninstall-local-plugin-manager:\n\ttrue\n"
        self.write(self.repo / "Makefile", own)
        self.assertIn(
            "conflict Makefile check, install-local-plugin-manager",
            self.setup_rollout("--apply"),
        )
        self.assertEqual(own, (self.repo / "Makefile").read_text())
        self.assertTrue((self.repo / (HOME + "make.mk")).is_file())

    def test_a_changed_tool_is_only_listed_until_it_is_applied(self):
        self.setup_rollout("--apply")
        tool = HOME + "tools/marketplace/marketplace.py"
        self.write(self.repo / tool, "changed\n")
        self.assertEqual(["update " + tool], self.setup_rollout())
        self.assertEqual("changed\n", (self.repo / tool).read_text())


if __name__ == "__main__":
    unittest.main()

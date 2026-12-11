"""local_plugins.py: the development marketplace built from local checkouts. Fictional data only; no host is started."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support.marketplace_tools import local_plugins as engine

NAMES = ("fictional-alpha", "fictional-beta")


class LocalPluginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "market"
        self.checkouts = {name: base / name for name in NAMES}
        entries = []
        for name, path in self.checkouts.items():
            repository = "https://github.com/example/" + name
            (path / "skills/example").mkdir(parents=True)
            (path / "skills/example/SKILL.md").write_text(
                "---\nname: example\ndescription: Fictional.\n---\n# Example\n"
            )
            (path / "plugin.json").write_text(
                json.dumps(
                    {"name": name, "description": "Fictional", "repository": repository}
                )
            )
            entries.append(
                {
                    "name": name,
                    "displayName": name,
                    "description": "Fictional",
                    "repository": repository + ".git",
                }
            )
        (self.root / ".local").mkdir(parents=True)
        (self.root / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "fictional-market",
                    "displayName": "Fictional Market",
                    "owner": {"name": "Fixture"},
                    "plugins": entries,
                }
            )
        )
        (self.root / ".local/marketplace.json").write_text(
            json.dumps(
                {"sources": {name: str(path) for name, path in self.checkouts.items()}}
            )
        )
        self.skill = self.checkouts[NAMES[1]] / "skills/example/SKILL.md"

    def install(self, target="codex"):
        return engine.install_local(self.root, target, dry_run=True)

    def files(self, folder):
        return {str(p): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def test_both_hosts_use_one_development_catalog_with_local_sources_only(self):
        with patch.object(engine.subprocess, "run") as run:
            for host in ("claude", "codex"):
                result = self.install(host)
                self.assertEqual("fictional-market-dev", result["marketplace"])
                self.assertEqual(set(NAMES), set(result["plugins"]))
                self.assertEqual(len(NAMES) + 1, len(result["commands"]))
                self.assertNotIn("https://", str(result["commands"]))
                catalog = Path(result["path"]) / (
                    ".claude-plugin/marketplace.json"
                    if host == "claude"
                    else ".agents/plugins/marketplace.json"
                )
                for item in json.loads(catalog.read_text())["plugins"]:
                    source = (
                        item["source"] if host == "claude" else item["source"]["path"]
                    )
                    self.assertEqual("./plugins/" + item["name"], source)
            run.assert_not_called()

    def test_an_edit_changes_the_snapshot_of_the_affected_plugin_only(self):
        first = self.install()
        self.skill.write_text("Changed fictional skill")
        second = self.install()
        versions = [
            [result["plugins"][name]["version"] for result in (first, second)]
            for name in NAMES
        ]
        self.assertEqual(versions[0][0], versions[0][1])
        self.assertNotEqual(versions[1][0], versions[1][1])
        copied = Path(second["path"]) / "plugins" / NAMES[1] / "skills/example/SKILL.md"
        self.assertEqual("Changed fictional skill", copied.read_text())

    def test_a_missing_checkout_keeps_the_previous_snapshot_and_runs_nothing(self):
        path = Path(self.install("claude")["path"])
        before = self.files(path)
        (self.root / ".local/marketplace.json").unlink()
        with patch.object(engine.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "LOCAL_CHECKOUT_MISSING"):
                engine.install_local(self.root, "claude")
            run.assert_not_called()
        self.assertEqual(before, self.files(path))

    def test_a_checkout_of_another_plugin_is_refused(self):
        (self.root / ".local/marketplace.json").write_text(
            json.dumps(
                {"sources": {name: str(self.checkouts[NAMES[0]]) for name in NAMES}}
            )
        )
        with self.assertRaisesRegex(ValueError, "LOCAL_IDENTITY_MISMATCH"):
            self.install()
        self.assertFalse((self.root / "dist").exists())

    def test_a_foreign_destination_is_not_replaced(self):
        output = self.root / "dist/local-development/claude-marketplace"
        output.mkdir(parents=True)
        (output / "keep").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "LOCAL_OUTPUT_FOREIGN"):
            self.install("claude")
        self.assertEqual("preserve", (output / "keep").read_text())

    def test_a_missing_or_failing_host_is_reported(self):
        with (
            patch.object(engine.shutil, "which", return_value=None),
            self.assertRaisesRegex(ValueError, "HOST_CLI_MISSING"),
        ):
            engine.install_local(self.root, "claude")
        with (
            patch.object(engine.shutil, "which", return_value="claude"),
            patch.object(
                engine.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(7, ["claude"]),
            ),
            self.assertRaisesRegex(ValueError, "HOST_COMMAND_FAILED"),
        ):
            engine.install_local(self.root, "claude")

    def test_the_example_file_is_never_runtime_configuration(self):
        (self.root / "local-marketplace.example.json").write_text(
            "{broken optional example"
        )
        self.assertEqual("fictional-market-dev", self.install()["marketplace"])

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_branch_switch_keeps_the_catalog_and_takes_the_current_checkout(self):
        def git(*args):
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(self.checkouts[NAMES[1]]),
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "-c",
                    "commit.gpgsign=false",
                    "-c",
                    "core.hooksPath=/dev/null",
                    *args,
                ],
                check=True,
                capture_output=True,
            )

        git("init", "-q")
        git("add", "--", "plugin.json", "skills")
        git("commit", "-qm", "Fictional base")
        git("branch", "-M", "main")
        first = self.install()
        git("switch", "-q", "-c", "fictional-branch")
        self.skill.write_text(self.skill.read_text() + "Committed on the branch.\n")
        git("commit", "-qam", "Fictional change")
        self.skill.write_text(self.skill.read_text() + "Not committed.\n")
        changed = self.install()
        self.assertEqual(first["path"], changed["path"])
        copied = (
            Path(changed["path"]) / "plugins" / NAMES[1] / "skills/example/SKILL.md"
        )
        self.assertEqual(self.skill.read_bytes(), copied.read_bytes())
        git("checkout", "-q", "--", "skills")
        git("switch", "-q", "main")
        self.assertEqual(
            first["plugins"][NAMES[1]]["version"],
            self.install()["plugins"][NAMES[1]]["version"],
        )


if __name__ == "__main__":
    unittest.main()

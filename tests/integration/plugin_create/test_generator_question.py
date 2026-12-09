"""R50: the generators ask first (--plan writes nothing), list what they wrote and create files with the usual mode."""

import os
import stat
import subprocess
import unittest

from tests.support.workflow_fixture import WorkflowFixture, flow


class GeneratorQuestionTests(WorkflowFixture, unittest.TestCase):
    def new_checkout(self, name):
        folder = self.root / name
        folder.mkdir()
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(folder),
                "remote",
                "add",
                "origin",
                "https://github.com/example/" + name + ".git",
            ],
            check=True,
        )
        return folder

    def test_a_plan_writes_nothing_and_names_every_file_then_the_run_lists_them(self):
        market = self.new_checkout("second-market")
        facts = dict(
            name="second-market",
            display_name="Second Market",
            owner="Fictional Publisher",
            message_language="de",
        )
        asked = flow.create_marketplace(market, plan=True, **facts)
        self.assertEqual([".git"], [p.name for p in market.iterdir()])
        self.assertTrue(asked["write_request"].startswith("Ich möchte Datei(en) ändern:"))
        self.assertTrue(asked["write_request"].endswith("Darf ich schreiben?"))
        done = flow.create_marketplace(market, **facts)
        for path in done["changed"]:
            relative = os.path.relpath(path, market)
            self.assertIn("* %s (anlegen)" % relative, asked["write_request"])
            self.assertIn("- " + relative, done["result_message"])
        self.assertIsNone(flow.create_marketplace(market, plan=True, **facts)["write_request"])

    def test_new_files_get_the_usual_mode_and_a_changed_file_keeps_its_own(self):
        market = self.new_checkout("modes")
        (market / ".gitignore").write_text("x\n")
        os.chmod(market / ".gitignore", 0o640)
        mask = os.umask(0o022)
        try:
            flow.create_marketplace(market, "modes", "Modes", "Fictional Publisher")
        finally:
            os.umask(mask)
        self.assertEqual(0o644, stat.S_IMODE((market / "marketplace.json").stat().st_mode))
        self.assertEqual(0o640, stat.S_IMODE((market / ".gitignore").stat().st_mode))

    def test_a_plugin_plan_writes_nothing_in_either_repository_and_names_both(self):
        before = {
            p: p.read_bytes()
            for root in (self.plugin, self.market)
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts
        }
        asked = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name=self.plugin.name,
            display_name="Fictional Plugin",
            description="Fictional",
            author="Fictional Publisher",
            license="deferred",
            languages=["de", "en"],
            default_language="de",
            plan=True,
        )
        self.assertIn("* plugin.json (create)", asked["write_request"])
        self.assertIn("* ../market/marketplace.json (change)", asked["write_request"])
        self.assertEqual(
            before,
            {
                p: p.read_bytes()
                for root in (self.plugin, self.market)
                for p in root.rglob("*")
                if p.is_file() and ".git" not in p.parts
            },
        )

    def snapshot(self, *roots):
        return {
            str(p): p.read_bytes()
            for base in roots
            for p in sorted(base.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(base).parts
        }

    def test_a_plugin_run_lists_what_it_wrote_and_creates_files_with_the_usual_mode(self):
        mask = os.umask(0o022)
        try:
            result = self.create()
        finally:
            os.umask(mask)
        for path in result["changed"]:
            self.assertIn(
                "- " + os.path.relpath(path, self.plugin), result["result_message"]
            )  # relative to the folder of the call
        self.assertEqual(0o644, stat.S_IMODE((self.plugin / "plugin.json").stat().st_mode))

    def test_an_associate_plan_writes_nothing_names_every_file_then_the_run_lists_and_modes_them(
        self,
    ):
        self.create_configured()
        second = self.new_checkout("second-market")
        flow.create_marketplace(
            second, "second-market", "Second Fictional Market", "Fictional Publisher"
        )
        before = self.snapshot(self.plugin, self.market, second)
        asked = flow.associate(self.plugin, second, plan=True)
        self.assertEqual(before, self.snapshot(self.plugin, self.market, second))
        self.assertTrue(asked["write_request"].endswith("May I write?"))
        mask = os.umask(0o022)
        try:
            done = flow.associate(self.plugin, second)
        finally:
            os.umask(mask)
        self.assertTrue(done["changed"])
        for path in done["changed"]:
            relative = os.path.relpath(path, self.plugin)
            self.assertIn(relative, asked["write_request"])
            self.assertIn("- " + relative, done["result_message"])
        self.assertEqual(
            0o644,
            stat.S_IMODE(
                (self.plugin / ".project/plugins/plugin-manager/local.json").stat().st_mode
            ),
        )
        self.assertIsNone(flow.associate(self.plugin, second, plan=True)["write_request"])

    def test_a_managed_executable_file_gets_the_usual_mode_of_the_machine(self):  # R50
        mask = os.umask(0o077)
        try:
            self.create()
        finally:
            os.umask(mask)
        self.assertEqual(0o700, stat.S_IMODE((self.plugin / "githooks/pre-commit").stat().st_mode))

    def test_a_failed_write_takes_back_the_folders_it_created(
        self,
    ):  # coding.md: roll back when a write fails
        from unittest.mock import patch

        files = {
            self.root / "fresh/inner/one.txt": b"one",
            self.root / "fresh/inner/two.txt": b"two",
        }
        real, calls = os.replace, {"n": 0}

        def failing(source, destination):
            calls["n"] += 1
            if calls["n"] > 1:
                raise OSError("forced failure")
            return real(source, destination)

        with patch.object(flow.os, "replace", side_effect=failing):
            with self.assertRaises(OSError):
                flow.apply(files)
        self.assertEqual(2, calls["n"])
        self.assertFalse((self.root / "fresh").exists())

    def test_a_temporary_file_that_cannot_be_written_does_not_stay(
        self,
    ):  # coding.md: roll back when a write fails
        from unittest.mock import Mock, patch

        real = flow.tempfile.NamedTemporaryFile

        def full(*args, **options):
            handle = real(*args, **options)
            handle.write = Mock(side_effect=OSError("forced failure"))
            return handle

        with patch.object(flow.tempfile, "NamedTemporaryFile", side_effect=full):
            with self.assertRaises(OSError):
                flow.apply({self.root / "fresh/inner/one.txt": b"one"})
        self.assertFalse((self.root / "fresh").exists())


if __name__ == "__main__":
    unittest.main()

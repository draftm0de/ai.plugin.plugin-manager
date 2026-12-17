"""The modules messages and ensure are optional: the real ensure.py of this checkout runs with `--skill setup`
against fictional repositories and brings a module only when it is asked for, when the repository holds it, or when
another module needs it."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ensure_copy
from tests.support.ensure_fixture import (
    ENSURE_FILES,
    FOLDER,
    MESSAGES,
    MESSAGES_FILES,
    MODULE_RULE,
    MODULES,
    RUNTIME,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
TEMPLATES = ROOT / "skills/setup/templates/sync"
MODULES_ONLY = (
    "--only",
    MODULES,
    "--only",
    MODULE_RULE,
)  # the module files and the rule that belongs to messages


def listing(files):
    """The lines for the given files, in the order ensure lists them."""
    return ["create " + name for name in sorted(files)]


class ModuleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.script = ensure_copy.install(self)

    def run_ensure(self, *extra):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.script),
                "--skill",
                "setup",
                "--target",
                str(self.repo),
                "--message-language",
                "en",
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def lines(self, *extra):
        result = self.run_ensure(*extra)
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def applied(self, expected, *extra):
        """Preview, then apply with the same lines; afterwards the same call lists nothing."""
        self.assertEqual(expected, self.lines(*extra))
        self.assertEqual(expected, self.lines(*extra, "--apply"))
        self.assertEqual([], self.lines(*extra))

    def hold(self, *names):
        """The files of the given modules, copied into the repository as an earlier setup left them."""
        for name in names:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEMPLATES / name, target)

    def present(self, name):
        return (self.repo / name).exists()

    def test_without_the_option_a_repository_without_modules_gets_none(self):
        self.assertEqual([], self.lines(*MODULES_ONLY))
        everything = self.lines("--apply")
        self.assertFalse([line for line in everything if "/plugin-manager/messages" in line])
        self.assertFalse([line for line in everything if "/plugin-manager/ensure" in line])
        self.assertNotIn("create " + MODULE_RULE, everything)
        self.assertFalse(self.present(MODULES))
        self.assertFalse(self.present(MODULE_RULE))

    def test_messages_brings_the_module_messages_and_its_rule_only(self):
        self.applied(listing([MODULE_RULE, *MESSAGES_FILES]), *MODULES_ONLY, "--module", "messages")
        self.assertFalse(self.present(FOLDER))
        self.assertEqual(
            [], self.lines(*MODULES_ONLY)
        )  # present now: nothing differs, no option needed

    def test_ensure_brings_both_modules_and_the_rule(self):
        self.applied(listing([MODULE_RULE, *RUNTIME]), *MODULES_ONLY, "--module", "ensure")
        self.assertTrue(self.present(FOLDER) and self.present(MESSAGES))

    def test_both_options_together_bring_the_same_as_ensure(self):
        self.assertEqual(
            self.lines(*MODULES_ONLY, "--module", "ensure"),
            self.lines(*MODULES_ONLY, "--module", "messages", "--module", "ensure"),
        )

    def test_a_repository_with_both_modules_gets_updates_and_creates_what_is_missing(self):
        self.hold(*RUNTIME, MODULE_RULE)
        (self.repo / RUNTIME[0]).write_text("changed\n")
        (self.repo / MESSAGES_FILES[0]).write_text("changed\n")
        (self.repo / MODULE_RULE).write_text("changed\n")
        (self.repo / ENSURE_FILES[-1]).unlink()
        expected = sorted(
            [
                "update " + MODULE_RULE,
                "update " + RUNTIME[0],
                "update " + MESSAGES_FILES[0],
                "create " + ENSURE_FILES[-1],
            ],
            key=lambda line: line.split(" ", 1)[1],
        )
        for option in ((), ("--module", "ensure"), ("--module", "messages")):
            with self.subTest(option=option):
                self.assertEqual(expected, self.lines(*MODULES_ONLY, *option))
        self.applied(expected, *MODULES_ONLY)

    def test_a_present_ensure_without_messages_gets_messages_as_a_dependency(self):
        self.hold(*ENSURE_FILES)
        self.applied(listing([MODULE_RULE, *MESSAGES_FILES]), *MODULES_ONLY)

    def test_a_present_messages_without_its_rule_gets_the_rule_and_not_ensure(self):
        self.hold(*MESSAGES_FILES)
        self.applied(listing([MODULE_RULE]), *MODULES_ONLY)
        self.assertFalse(self.present(FOLDER))

    def test_the_rule_stays_and_is_updated_where_the_module_is_present(self):
        self.hold(*MESSAGES_FILES, MODULE_RULE)
        self.assertEqual([], self.lines(*MODULES_ONLY))
        (self.repo / MODULE_RULE).write_text("own wording\n")
        self.applied(["update " + MODULE_RULE], *MODULES_ONLY)

    def test_a_rule_without_its_module_belongs_to_the_plugin_stays_and_is_updated(self):
        self.hold(MODULE_RULE)
        self.assertEqual([], self.lines(*MODULES_ONLY))  # equal: nothing to do
        (self.repo / MODULE_RULE).write_text("own wording\n")
        self.applied(["update " + MODULE_RULE], *MODULES_ONLY)
        self.assertFalse(self.present(MODULES))
        self.assertEqual([], self.lines(*MODULES_ONLY, "--apply"))
        self.assertTrue(self.present(MODULE_RULE))

    def test_an_absent_rule_without_the_module_and_without_a_request_is_not_created(self):
        self.assertEqual([], self.lines(*MODULES_ONLY, "--apply"))
        self.assertEqual([], self.lines(*MODULES_ONLY))
        self.assertFalse(self.present(MODULE_RULE))

    def test_nothing_is_ever_removed(self):
        self.hold(*RUNTIME, MODULE_RULE)
        (self.repo / MODULES / "ensure/own.md").write_text("mine\n")
        (self.repo / MODULES / "messages/own.md").write_text("mine\n")
        self.lines("--module", "messages", "--apply")
        self.assertEqual("mine\n", (self.repo / MODULES / "ensure/own.md").read_text())
        self.assertEqual("mine\n", (self.repo / MODULES / "messages/own.md").read_text())

    def test_only_keeps_restricting_what_a_module_request_brings(self):
        self.applied(
            listing(ENSURE_FILES),
            "--only",
            FOLDER,
            "--module",
            "ensure",
        )
        self.assertFalse(self.present(MESSAGES))
        self.assertEqual(listing([MODULE_RULE, *MESSAGES_FILES]), self.lines(*MODULES_ONLY))

    def test_a_module_name_that_does_not_exist_is_refused(self):
        for name in ("other", "Messages", ""):
            with self.subTest(name=name):
                result = self.run_ensure("--module", name, "--apply")
                self.assertNotEqual(0, result.returncode)
                self.assertEqual("", result.stdout)
                self.assertEqual([], list(self.repo.iterdir()))

    def test_a_link_in_place_of_the_module_folder_is_refused(self):
        outside = self.repo.parent / (self.repo.name + "-outside")
        outside.mkdir()
        self.addCleanup(shutil.rmtree, outside)
        (self.repo / "skills").mkdir()
        (self.repo / "skills/_plugins").symlink_to(outside)
        result = self.run_ensure(*MODULES_ONLY, "--module", "messages", "--apply")
        self.assertEqual((1, ""), (result.returncode, result.stdout))
        self.assertIn("is a link", result.stderr)
        self.assertEqual([], list(outside.iterdir()))


if __name__ == "__main__":
    unittest.main()

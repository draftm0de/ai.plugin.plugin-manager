"""R26: an unexpected failure of a command that only reads says that nothing was changed; a command that writes says that this is not known."""

import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import modify
from runtime_context import resolve
from state import cli

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())

NOTHING = {"en": "Nothing was changed.", "de": "Es wurde nichts geändert."}
UNSURE = {
    "en": "Whether anything was changed is not known.",
    "de": "Ob etwas geändert wurde, ist nicht bekannt.",
}


def stderr_of(main, argv, ctx):
    err = io.StringIO()
    with mock.patch.object(sys, "stderr", err):
        status = main(argv, ctx)
    return status, err.getvalue()


class ReadOnlyCommandsSayNothingWasChanged(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.folder = box.name

    def check(self, main, argv, ctx, patched, expected):
        for language in ("en", "de"):
            with self.subTest(argv=argv, language=language), patched:
                status, text = stderr_of(main, argv + ["--message-language", language], ctx)
                self.assertEqual(1, status)
                self.assertIn(
                    "the cause is not known"
                    if language == "en"
                    else "die Ursache nicht bekannt ist",
                    text,
                )
                self.assertIn(expected[language], text)
                other = UNSURE if expected is NOTHING else NOTHING
                self.assertNotIn(other[language], text)

    def test_the_setup_operations_that_read_say_nothing_was_changed(self):
        ctx = resolve(ROOT / "skills/setup/scripts/setup_state.py")
        for argv in (["status", "--target", self.folder], ["questions", "--target", self.folder]):
            patched = (
                mock.patch.object(cli.reporting, "read_status", side_effect=RuntimeError("boom"))
                if argv[0] == "status"
                else mock.patch.object(cli.questions, "questions", side_effect=RuntimeError("boom"))
            )
            self.check(cli.main, argv, ctx, patched, NOTHING)

    def test_a_setup_operation_that_writes_says_it_is_not_known(self):
        ctx = resolve(ROOT / "skills/setup/scripts/setup_state.py")
        self.check(
            cli.main,
            ["setup", "--target", self.folder],
            ctx,
            mock.patch.object(cli.skeleton, "setup", side_effect=RuntimeError("boom")),
            UNSURE,
        )

    def test_modify_says_nothing_was_changed_only_for_a_dry_run(self):
        ctx = resolve(ROOT / "skills/modify/scripts/modify.py")

        def patched():
            return mock.patch.object(modify, "modify", side_effect=RuntimeError("boom"))

        self.check(
            modify.main,
            ["--root", self.folder, "--name", "demo", "--dry-run"],
            ctx,
            patched(),
            NOTHING,
        )
        self.check(modify.main, ["--root", self.folder, "--name", "demo"], ctx, patched(), UNSURE)


if __name__ == "__main__":
    unittest.main()

"""A sync template whose text holds the line `standard-version: <integer>` is a versioned copy: a differing copy in the
repository is listed with its own verb and is replaced only by `--apply` together with its exact path in `--only`; a newer
copy is never replaced. Every other file keeps the update behaviour of test_ensure.py."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.integration.ensure.test_ensure import EnsureBase, snapshot
from tests.support import ensure_copy
from tests.support.ensure_fixture import STANDARD

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
DOC = "doc/standard.md"


def text(number, body="Body\n"):
    return f"# Standard\n\nstandard-version: {number}\n\n{body}"


class VersionedBase(EnsureBase):
    def setUp(self):
        super().setUp()
        self.shared("sync/" + DOC, text(2))

    def copy(self, content):
        self.write(self.repo, DOC, content)

    def stays(self, content, *extra):
        """The call writes nothing into the copy."""
        self.assertEqual(content, self.text(DOC))
        for call in (extra, (*extra, "--apply")):
            self.lines(*call)
            self.assertEqual(content, self.text(DOC))


class ListingTests(VersionedBase):
    def test_an_equal_copy_is_not_listed_and_a_missing_one_is_created(self):
        self.copy(text(2))
        self.check()
        (self.repo / DOC).unlink()
        self.applied("create " + DOC)
        self.assertEqual(text(2), self.text(DOC))

    def test_a_lower_number_is_outdated(self):
        for copy in (text(1), text(1, "Other\n"), text(0)):
            with self.subTest(copy=copy):
                self.copy(copy)
                self.check("standard-outdated " + DOC)

    def test_the_same_number_with_another_text_is_changed(self):
        self.copy(text(2, "Own edit\n"))
        self.check("standard-changed " + DOC)

    def test_a_higher_number_is_newer(self):
        for copy in (text(3), text(3, "Other\n"), text(20)):
            with self.subTest(copy=copy):
                self.copy(copy)
                self.check("standard-newer " + DOC)

    def test_numbers_are_compared_as_numbers(self):
        self.shared("sync/" + DOC, text(10))
        self.copy(text(9))
        self.check("standard-outdated " + DOC)
        self.copy(text(100))
        self.check("standard-newer " + DOC)
        self.shared("sync/" + DOC, text(2))
        self.copy(text(10))
        self.check("standard-newer " + DOC)

    def test_a_number_that_cannot_be_read_is_changed(self):
        unreadable = {
            "no line": "# Standard\n\nBody\n",
            "two lines": "# Standard\nstandard-version: 1\nstandard-version: 1\n\nBody\n",
            "two different lines": "# Standard\nstandard-version: 1\nstandard-version: 3\n",
            "leading zero": text("02"),
            "not an integer": text("x"),
            "a decimal": text("2.0"),
            "negative": text("-2"),
            "empty": text(""),
            "trailing text": text("2 and more"),
            "not at the start of the line": "# Standard\n\n standard-version: 1\n",
            "after the fifth line": "1\n2\n3\n4\n5\nstandard-version: 1\n",
        }
        for label, copy in unreadable.items():
            with self.subTest(label):
                self.copy(copy)
                self.check("standard-changed " + DOC)

    def test_the_line_within_the_first_five_lines_counts_whichever_of_them_it_is(self):
        self.copy("1\n2\n3\n4\nstandard-version: 1\nlater\n")
        self.check("standard-outdated " + DOC)

    def test_a_copy_that_differs_only_in_the_mode_is_equal(self):
        self.copy(text(2))
        (self.repo / DOC).chmod(0o755)
        self.check()

    def test_a_template_that_is_not_valid_is_an_ordinary_sync_file(self):
        invalid = {
            "no line": "# Standard\n\nBody\n",
            "two lines": "# Standard\nstandard-version: 2\nstandard-version: 2\n",
            "leading zero": text("02"),
            "not an integer": text("two"),
            "after the fifth line": "1\n2\n3\n4\n5\nstandard-version: 2\n",
        }
        for label, delivered in invalid.items():
            with self.subTest(label):
                self.shared("sync/" + DOC, delivered)
                for copy in (text(1), text(3), "own\n"):
                    self.copy(copy)
                    self.check("update " + DOC)
                self.copy(delivered)
                self.check()

    def test_other_sync_files_are_updated_as_before_beside_a_versioned_one(self):
        self.shared("sync/tool.py", "print('tool')\n")
        self.shared("sync/doc/plain.md", "# plain\n\nno version\n")
        self.write(self.repo, "tool.py", "own\n")
        self.write(self.repo, "doc/plain.md", "own\n")
        self.copy(text(1))
        self.check("update doc/plain.md", "standard-outdated " + DOC, "update tool.py")


class ApplyTests(VersionedBase):
    def test_apply_alone_writes_none_of_the_three_cases_and_still_lists_them(self):
        for label, content in (
            ("outdated", text(1)),
            ("changed", text(2, "Own\n")),
            ("newer", text(3)),
        ):
            with self.subTest(label):
                self.copy(content)
                self.assertEqual(["standard-" + label + " " + DOC], self.lines("--apply"))
                self.assertEqual(content, self.text(DOC))

    def test_apply_alone_writes_what_is_missing_and_the_other_files(self):
        self.shared("sync/tool.py", "print('tool')\n")
        self.write(self.repo, "tool.py", "own\n")
        self.copy(text(1))
        self.assertEqual(["standard-outdated " + DOC, "update tool.py"], self.lines("--apply"))
        self.assertEqual(text(1), self.text(DOC))
        self.assertEqual("print('tool')\n", self.text("tool.py"))

    def test_the_exact_path_with_apply_replaces_an_outdated_or_a_changed_copy(self):
        for label, content in (("outdated", text(1)), ("changed", text(2, "Own\n"))):
            with self.subTest(label):
                self.copy(content)
                self.check("standard-" + label + " " + DOC, extra=("--only", DOC))
                self.assertEqual(content, self.text(DOC))  # no write without --apply
                self.assertEqual(
                    ["standard-" + label + " " + DOC], self.lines("--apply", "--only", DOC)
                )
                self.assertEqual(text(2), self.text(DOC))
                self.assertEqual([], self.lines())

    def test_an_unreadable_number_is_replaced_like_a_changed_copy(self):
        self.copy(text("02"))
        self.assertEqual(["standard-changed " + DOC], self.lines("--apply", "--only", DOC))
        self.assertEqual(text(2), self.text(DOC))

    def test_a_prefix_lists_the_copy_and_never_writes_it(self):
        for label, content in (("outdated", text(1)), ("changed", text(2, "Own\n"))):
            for prefix in ("doc", "doc/", "doc/standard", "doc/standard.m", ""):
                with self.subTest(label=label, prefix=prefix):
                    self.copy(content)
                    only = ("--only", prefix) if prefix else ()
                    expected = (
                        []
                        if prefix in ("doc/standard", "doc/standard.m")
                        else ["standard-" + label + " " + DOC]
                    )
                    self.assertEqual(expected, self.lines("--apply", *only))
                    self.assertEqual(content, self.text(DOC))

    def test_a_newer_copy_is_never_written_not_even_with_the_exact_path(self):
        content = text(3, "Newer\n")
        self.copy(content)
        before = snapshot(self.repo)
        for call in (("--only", DOC), ("--only", DOC, "--only", DOC)):
            self.assertEqual(["standard-newer " + DOC], self.lines("--apply", *call))
            self.assertEqual(content, self.text(DOC))
            self.assertEqual(before, snapshot(self.repo))

    def test_a_newer_copy_stays_while_the_other_named_files_are_written(self):
        self.shared("sync/other.md", "# other\n\nstandard-version: 1\n")
        self.shared("sync/tool.py", "print('tool')\n")
        self.write(self.repo, "tool.py", "own\n")
        self.write(self.repo, "other.md", "# other\n\nstandard-version: 0\n")
        newer = text(3)
        self.copy(newer)
        call = ("--only", DOC, "--only", "other.md", "--only", "tool.py")
        expected = ["standard-newer " + DOC, "standard-outdated other.md", "update tool.py"]
        self.assertEqual(expected, self.lines("--apply", *call))
        self.assertEqual(newer, self.text(DOC))
        self.assertEqual("print('tool')\n", self.text("tool.py"))
        self.assertEqual("# other\n\nstandard-version: 1\n", self.text("other.md"))
        self.assertEqual(["standard-newer " + DOC], self.lines())

    def test_only_the_file_named_exactly_is_replaced(self):
        self.shared("sync/other.md", "# other\n\nstandard-version: 1\n")
        self.write(self.repo, "other.md", "# other\n\nstandard-version: 0\n")
        self.copy(text(1))
        self.lines("--apply", "--only", DOC, "--only", "other")  # a prefix of the other file only
        self.assertEqual(text(2), self.text(DOC))
        self.assertEqual("# other\n\nstandard-version: 0\n", self.text("other.md"))
        self.lines("--apply", "--only", DOC, "--only", "other.md")
        self.assertEqual("# other\n\nstandard-version: 1\n", self.text("other.md"))

    def test_a_replaced_copy_takes_the_executable_bit_of_the_template(self):
        self.shared("sync/" + DOC, text(2)).chmod(0o755)
        self.copy(text(1))
        (self.repo / DOC).chmod(0o644)
        self.lines("--apply", "--only", DOC)
        self.assertTrue(os.access(self.repo / DOC, os.X_OK))
        self.assertEqual(text(2), self.text(DOC))


class StandardTests(unittest.TestCase):
    """The communication standard of this checkout, brought into a repository by the real script."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.script = ensure_copy.install(self)
        self.delivered = (ROOT / STANDARD).read_text(encoding="utf-8")
        self.number = int(
            re.search(r"^standard-version: (\d+)$", self.delivered, re.MULTILINE).group(1)
        )

    def ensure(self, *extra):
        result = subprocess.run(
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
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def version(self, number):
        return self.delivered.replace(
            f"standard-version: {self.number}", f"standard-version: {number}", 1
        )

    def test_the_standard_is_the_one_versioned_copy(self):
        self.assertEqual(["create " + STANDARD], self.ensure("--only", STANDARD, "--apply"))
        self.assertEqual(self.delivered, (self.repo / STANDARD).read_text(encoding="utf-8"))
        self.assertEqual([], self.ensure("--only", STANDARD))
        for number, verb in ((self.number - 1, "outdated"), (self.number + 1, "newer")):
            with self.subTest(verb):
                (self.repo / STANDARD).write_text(self.version(number), encoding="utf-8")
                self.assertEqual([f"standard-{verb} {STANDARD}"], self.ensure("--only", STANDARD))
        (self.repo / STANDARD).write_text(self.delivered + "own\n", encoding="utf-8")
        self.assertEqual([f"standard-changed {STANDARD}"], self.ensure("--only", STANDARD))

    def test_a_folder_prefix_never_writes_the_standard_and_the_exact_path_does(self):
        folder = STANDARD.rsplit("/", 1)[0]
        (self.repo / folder).mkdir(parents=True)
        own = self.delivered + "own\n"
        (self.repo / STANDARD).write_text(own, encoding="utf-8")
        for prefix in ("skills/_shared", folder):
            self.assertEqual(
                [f"standard-changed {STANDARD}"], self.ensure("--only", prefix, "--apply")
            )
            self.assertEqual(own, (self.repo / STANDARD).read_text(encoding="utf-8"))
        self.assertEqual(
            [f"standard-changed {STANDARD}"], self.ensure("--only", STANDARD, "--apply")
        )
        self.assertEqual(self.delivered, (self.repo / STANDARD).read_text(encoding="utf-8"))
        self.assertEqual([], self.ensure("--only", STANDARD))


if __name__ == "__main__":
    unittest.main()

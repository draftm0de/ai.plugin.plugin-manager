"""R16: scripts/build_hashes.py builds and scripts/verify/hashes.py checks the generated hash files (fictional kinds only)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
TOOLS = {"build": ROOT / "scripts/build_hashes.py", "check": ROOT / "scripts/verify/hashes.py"}


class ToolBase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "skills/_shared/manifests").mkdir(parents=True)
        self.write(
            "skills/_shared/manifests/demo.json",
            json.dumps({"schema_version": 1, "product": None, "derived": []}),
        )
        self.write("skills/_shared/templates/demo/sync/b.txt", "bee\n")
        self.write("skills/_shared/templates/demo/sync/a/run.sh", "#!/bin/sh\n", mode=0o755)
        self.write("skills/_shared/templates/demo/seed/once.md", "seed\n")

    def write(self, relative, text, mode=0o644):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)

    def run_tool(self, action):
        return subprocess.run(
            [sys.executable, "-B", str(TOOLS[action]), "--source", str(self.root)],
            capture_output=True,
            text=True,
        )

    def sync_path(self):
        return self.root / "skills/_shared/manifests/demo.sync.json"

    def build_ok(self):
        result = self.run_tool("build")
        self.assertEqual(0, result.returncode, result.stderr)


class BuildSafetyTests(ToolBase):
    def second_kind(self):
        self.write("skills/_shared/templates/zeta/sync/c.txt", "sea\n")

    def test_a_later_kind_with_a_problem_leaves_every_hash_file_unchanged(self):  # R47
        self.build_ok()
        before = self.sync_path().read_bytes()
        self.write("skills/_shared/templates/demo/sync/b.txt", "changed\n")
        self.second_kind()
        os.mkfifo(self.root / "skills/_shared/templates/zeta/sync/pipe")
        self.assertEqual(1, self.run_tool("build").returncode)
        self.assertEqual(before, self.sync_path().read_bytes())

    def test_a_failing_second_write_restores_the_first_and_leaves_no_temporary_file(self):  # R47
        self.build_ok()
        before = self.sync_path().read_bytes()
        self.write("skills/_shared/templates/demo/sync/b.txt", "changed\n")
        self.second_kind()
        code = (
            "import os, sys; sys.path.insert(0, sys.argv[1]); import build_hashes\n"
            "real = os.replace\n"
            "def replace(a, b):\n"
            '    if str(b).endswith("zeta.sync.json"): raise OSError("fictional")\n'
            "    real(a, b)\n"
            "build_hashes.os.replace = replace\n"
            'sys.exit(build_hashes.main(["--source", sys.argv[2]]))\n'
        )
        result = subprocess.run(
            [sys.executable, "-B", "-c", code, str(ROOT / "scripts"), str(self.root)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn("Nothing was changed.", result.stderr)
        self.assertEqual(before, self.sync_path().read_bytes())
        self.assertEqual(
            ["demo.json", "demo.sync.json"],
            sorted(p.name for p in self.sync_path().parent.iterdir()),
        )

    def test_the_file_mode_of_a_hash_file_is_kept(self):  # R47
        self.build_ok()
        self.sync_path().chmod(0o640)
        self.write("skills/_shared/templates/demo/sync/b.txt", "changed\n")
        self.build_ok()
        self.assertEqual(0o640, self.sync_path().stat().st_mode & 0o777)

    def test_a_new_hash_file_gets_the_usual_mode_of_the_machine(self):  # R47
        old = os.umask(0o027)
        try:
            self.build_ok()
        finally:
            os.umask(old)
        self.assertEqual(0o640, self.sync_path().stat().st_mode & 0o777)


class BuildTests(ToolBase):
    def test_build_lists_only_sync_files_sorted_with_hash_and_executable_and_is_deterministic(self):
        self.build_ok()
        first = self.sync_path().read_bytes()
        data = json.loads(first)
        self.assertEqual(["a/run.sh", "b.txt"], list(data["files"]))
        self.assertEqual([True, False], [v["executable"] for v in data["files"].values()])
        self.assertEqual({"schema_version", "files", "removed"}, set(data))
        self.assertEqual([], data["removed"])
        self.assertTrue(first.endswith(b"\n"))
        self.assertNotIn("once.md", json.dumps(data))  # seeds are never hashed
        self.build_ok()
        self.assertEqual(first, self.sync_path().read_bytes())
        self.assertEqual(
            "", self.run_tool("build").stdout
        )  # unchanged: nothing is rewritten or announced

    def test_the_announcement_of_a_written_file_is_worded_in_the_language_of_the_call(self):  # R47
        for language, line in (
            ("de", "Ich habe skills/_shared/manifests/demo.sync.json geschrieben."),
            ("en", "I wrote skills/_shared/manifests/demo.sync.json."),
        ):
            self.sync_path().unlink(missing_ok=True)
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(TOOLS["build"]),
                    "--source",
                    str(self.root),
                    "--message-language",
                    language,
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(line + "\n", result.stdout)

    def test_build_keeps_tombstones_and_rejects_overlap(self):
        self.write(
            "skills/_shared/manifests/demo.sync.json",
            json.dumps({"schema_version": 1, "files": {}, "removed": ["gone.md"]}),
        )
        self.build_ok()
        self.assertEqual(["gone.md"], json.loads(self.sync_path().read_text())["removed"])
        self.write(
            "skills/_shared/manifests/demo.sync.json",
            json.dumps({"schema_version": 1, "files": {}, "removed": ["b.txt"]}),
        )
        before = self.sync_path().read_bytes()
        result = self.run_tool("build")
        self.assertEqual(1, result.returncode)
        self.assertIn("b.txt", result.stderr)
        self.assertEqual(before, self.sync_path().read_bytes())


class CheckTests(ToolBase):
    def setUp(self):
        super().setUp()
        self.build_ok()

    def assert_fails(self, *fragments):
        result = self.run_tool("check")
        self.assertEqual((1, ""), (result.returncode, result.stderr))
        answer = json.loads(result.stdout)
        self.assertFalse(answer["valid"])
        for fragment in fragments:
            self.assertIn(fragment, " ".join(answer["errors"]))

    def test_green_after_build(self):
        result = self.run_tool("check")
        self.assertEqual(
            (0, True, 1),
            (
                result.returncode,
                json.loads(result.stdout)["valid"],
                json.loads(result.stdout)["sync_structures"],
            ),
        )

    def test_changed_bytes_fail_naming_the_path(self):
        self.write("skills/_shared/templates/demo/sync/b.txt", "changed\n")
        self.assert_fails("the content of the file b.txt differs")

    def test_executable_flip_fails(self):
        (self.root / "skills/_shared/templates/demo/sync/a/run.sh").chmod(0o644)
        self.assert_fails("the executable setting of the file a/run.sh differs")

    def test_unlisted_and_missing_files_fail(self):
        self.write("skills/_shared/templates/demo/sync/new.txt", "x")
        (self.root / "skills/_shared/templates/demo/sync/b.txt").unlink()
        self.assert_fails(
            "the file new.txt is among the synchronized files but not listed in",
            "lists the file b.txt, but it is missing among the synchronized files",
        )

    def test_missing_sync_file_invalid_file_overlap_and_noncanonical_form_fail(self):
        original = self.sync_path().read_text()
        self.sync_path().unlink()
        self.assert_fails(
            "demo.sync.json of the synchronized files is missing", "make build-skeleton-hashes"
        )
        self.sync_path().write_text("{not json")
        self.assert_fails("has a content this version does not read")
        data = json.loads(original)
        data["removed"] = ["b.txt"]
        self.sync_path().write_text(json.dumps(data, indent=2) + "\n")
        self.assert_fails("names the same file as synchronized and as removed (b.txt)")
        self.sync_path().write_text(original.replace("\n", "", 1))
        self.assert_fails("not in its canonical form")

    def test_seed_changes_and_symlinks(self):
        self.write("skills/_shared/templates/demo/seed/once.md", "edited seed\n")
        self.assertEqual(0, self.run_tool("check").returncode)  # seeds are not hashed
        (self.root / "skills/_shared/templates/demo/sync/link.txt").symlink_to(self.root)
        self.assert_fails("contain the link link.txt")

    def test_a_link_as_the_sync_folder_or_as_the_hash_file_fails_before_anything_is_read(
        self,
    ):  # R47
        sync = self.root / "skills/_shared/templates/demo/sync"
        moved = self.root / "elsewhere"
        shutil.move(str(sync), str(moved))
        sync.symlink_to(moved, target_is_directory=True)
        self.assert_fails("contain the link templates/demo/sync")
        sync.unlink()
        shutil.move(str(moved), str(sync))
        self.assertEqual(0, self.run_tool("check").returncode)
        copy = self.root / "copy.sync.json"
        shutil.move(str(self.sync_path()), str(copy))
        self.sync_path().symlink_to(copy)
        self.assert_fails("contain the link manifests/demo.sync.json")

    def test_a_special_file_below_the_sync_folder_fails_and_is_never_read(self):  # R47
        os.mkfifo(self.root / "skills/_shared/templates/demo/sync/pipe")
        for action in ("check", "build"):
            result = subprocess.run(
                [sys.executable, "-B", str(TOOLS[action]), "--source", str(self.root)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(1, result.returncode, action)
            self.assertIn("the special file pipe", result.stdout + result.stderr, action)


if __name__ == "__main__":
    unittest.main()

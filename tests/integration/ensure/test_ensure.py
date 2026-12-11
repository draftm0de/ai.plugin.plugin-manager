"""R63: ensure brings what a skill needs into a repository. The real script runs in a copy inside a fictional plugin, with
fictional templates; this is also how another plugin would carry it."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support import bound
from tests.support.ensure_fixture import (
    MAKE_FILE,
    MODULES,
    RULES,
    RULES_FOLDER,
    RUNTIME,
    TOOLS,
    TOOLS_FOLDER,
)
from tests.support.workflow_fixture import load

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SHARED = "skills/_shared"
ENSURE = "skills/_plugins/plugin-manager/ensure"
START, END = "<!-- plugin:demo-plugin -->", "<!-- /plugin:demo-plugin -->"
DELIVERED = ["create " + relative for relative in RUNTIME]
RULED = ["create " + relative for relative in RULES]
MADE = ["create " + relative for relative in TOOLS]
HOME = [
    "create " + MAKE_FILE,
    *RULED,
    *MADE,
]  # everything below .plugins/, in the order of the list


def snapshot(root):
    """Every file with its bytes and mode, every folder and link."""
    return {
        str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mode & 0o777)
        if p.is_file() and not p.is_symlink()
        else None
        for p in sorted(root.rglob("*"))
    }


class EnsureBase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.plugin, self.repo = base / "plugin", base / "repo"
        self.repo.mkdir()
        shutil.copytree(
            ROOT / MODULES,
            self.plugin / MODULES,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        (self.plugin / "plugin.json").write_text(json.dumps({"name": "demo-plugin"}))
        self.write(self.plugin, "skills/work/SKILL.md", "# work\n")

    def write(self, root, relative, text):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def shared(self, relative, text):
        return self.write(self.plugin, SHARED + "/templates/" + relative, text)

    def own(self, relative, text):
        return self.write(self.plugin, "skills/work/templates/" + relative, text)

    def text(self, relative):
        return (self.repo / relative).read_bytes().decode()

    def run_script(self, *extra, skill="work", target=None):
        script = self.plugin / ENSURE / "ensure.py"
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(script),
                "--skill",
                skill,
                "--target",
                str(target or self.repo),
                "--message-language",
                "en",
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def lines(self, *extra):
        result = self.run_script(*extra)
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def check(self, *expected, extra=()):
        """Without --apply: names the changes and writes nothing."""
        before = snapshot(self.repo)
        self.assertEqual(list(expected), self.lines(*extra))
        self.assertEqual(before, snapshot(self.repo))

    def applied(self, *expected, extra=()):
        """The same lines with --apply; afterwards nothing is left to do."""
        self.check(*expected, extra=extra)
        self.assertEqual(list(expected), self.lines("--apply", *extra))
        self.assertEqual([], self.lines(*extra))


class SeedTests(EnsureBase):
    def test_a_missing_file_is_created_with_the_name_of_the_plugin(self):
        self.shared("seed/docs/start.md", "Made by {plugin}.\n")
        self.applied("create docs/start.md")
        self.assertEqual("Made by demo-plugin.\n", self.text("docs/start.md"))

    def test_an_existing_file_stays_whether_it_differs_or_not(self):
        self.shared("seed/start.md", "template\n")
        for content in ("template\n", "own\n"):
            with self.subTest(content=content):
                self.write(self.repo, "start.md", content)
                self.check()
                self.assertEqual(content, self.text("start.md"))


class SyncTests(EnsureBase):
    def test_missing_equal_and_differing(self):
        self.shared("sync/tool.py", "print('{plugin}')\n")
        self.applied("create tool.py")
        self.assertEqual("print('{plugin}')\n", self.text("tool.py"))  # copied as it is
        self.write(self.repo, "tool.py", "changed\n")
        self.applied("update tool.py")
        self.assertEqual("print('{plugin}')\n", self.text("tool.py"))

    def test_the_executable_bit_follows_the_template(self):
        self.shared("sync/run.sh", "#!/bin/sh\n").chmod(0o755)
        self.applied("create run.sh")
        self.assertTrue(os.access(self.repo / "run.sh", os.X_OK))
        (self.repo / "run.sh").chmod(0o644)
        self.applied("update run.sh")
        self.assertTrue(os.access(self.repo / "run.sh", os.X_OK))


class SectionTests(EnsureBase):
    def setUp(self):
        super().setUp()
        self.shared("section/AGENTS.md", "Call /{plugin}:work.\n")
        self.section = f"{START}\nCall /demo-plugin:work.\n{END}\n"

    def test_a_missing_file_holds_only_the_section(self):
        self.applied("create AGENTS.md")
        self.assertEqual(self.section, self.text("AGENTS.md"))

    def test_the_section_is_added_at_the_end_and_the_rest_stays(self):
        for before, gap in (
            ("# Own", "\n\n"),
            ("# Own\n", "\n"),
            ("# Own\n\n", ""),
            ("", ""),
        ):
            with self.subTest(before=before):
                self.write(self.repo, "AGENTS.md", before)
                self.applied("section AGENTS.md")
                self.assertEqual(before + gap + self.section, self.text("AGENTS.md"))

    def test_only_the_own_section_is_updated(self):
        head = "# Own\n<!-- plugin:other -->\nold\n<!-- /plugin:other -->\n"
        tail = "\nAfter, without a newline"
        self.write(self.repo, "AGENTS.md", f"{head}{START}\nold\n{END}\n{tail}")
        self.applied("section AGENTS.md")
        self.assertEqual(head + self.section + tail, self.text("AGENTS.md"))

    def test_windows_line_endings_stay(self):
        self.write(self.repo, "AGENTS.md", "# Own\r\n")
        self.applied("section AGENTS.md")
        self.assertEqual(
            "# Own\r\n\r\n" + self.section.replace("\n", "\r\n"), self.text("AGENTS.md")
        )

    def test_a_seed_and_a_section_for_the_same_file(self):
        self.shared("seed/AGENTS.md", "# Rules\n")
        self.applied("create AGENTS.md")
        self.assertEqual("# Rules\n\n" + self.section, self.text("AGENTS.md"))


class SelectionTests(EnsureBase):
    def test_nothing_to_do_without_templates(self):
        self.check()

    def test_shared_and_skill_templates_together_without_foreign_ones(self):
        self.shared("seed/a.md", "a\n")
        self.own("seed/b.md", "b\n")
        self.own("loose.md", "not below a kind\n")
        self.shared("plugin/seed/c.md", "another folder\n")
        self.shared("seed/__pycache__/x.pyc", "x")
        self.shared("seed/.DS_Store", "x")
        self.write(self.plugin, "skills/other/SKILL.md", "# other\n")
        self.write(self.plugin, "skills/other/templates/seed/d.md", "d\n")
        self.applied("create a.md", "create b.md")

    def test_only_restricts_to_paths_below_the_prefix(self):
        for name in ("docs/de/a.md", "docs/en/a.md", "docs/dex.md", "top.md"):
            self.own("seed/" + name, "x\n")
        self.applied("create docs/de/a.md", extra=("--only", "docs/de/"))
        self.applied(
            "create docs/en/a.md",
            "create top.md",
            extra=("--only", "docs/en", "--only", "top.md"),
        )
        self.assertFalse((self.repo / "docs/dex.md").exists())


class RefusalTests(EnsureBase):
    def refused(self, cause, *extra, **call):
        before = snapshot(self.repo)
        for apply in ((), ("--apply",)):
            result = self.run_script(*apply, *extra, **call)
            self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
            self.assertIn(cause, result.stderr)
            self.assertIn("Nothing was changed.", result.stderr)
            self.assertEqual(before, snapshot(self.repo))
        return result.stderr

    def test_the_message_names_the_call_of_the_skill(self):
        message = self.refused("does not exist", target=self.repo / "absent")
        self.assertIn("/demo-plugin:work", message)

    def test_a_skill_name_that_leaves_the_folder(self):
        self.refused("there is no skill", skill="../work")

    def test_a_missing_target(self):
        self.refused("does not exist", target=self.repo / "absent")

    def test_the_installation_of_the_plugin(self):
        self.shared("seed/a.md", "a\n")
        for target in (self.plugin, self.plugin / "skills"):
            with self.subTest(target=target.name):
                self.refused("installation of the running plugin", target=target)
        self.assertFalse((self.plugin / "a.md").exists())

    def test_a_link_in_the_target(self):
        self.shared("seed/a.md", "a\n")
        self.shared("seed/docs/b.md", "b\n")
        outside = self.repo.parent / "outside"
        outside.mkdir()
        for link, to in (("docs", outside), ("a.md", outside / "a.md")):
            with self.subTest(link=link):
                (self.repo / link).symlink_to(to)
                self.refused("is a link")
                (self.repo / link).unlink()
        self.assertEqual([], list(outside.iterdir()))

    def test_a_link_in_the_templates(self):
        real = self.write(self.plugin, "elsewhere.md", "x\n")
        self.shared("seed/a.md", "a\n")
        (self.plugin / SHARED / "templates/seed/b.md").symlink_to(real)
        self.refused("is a link")

    def test_something_else_where_a_file_belongs(self):
        self.shared("seed/docs/a.md", "a\n")
        (self.repo / "docs/a.md").mkdir(parents=True)
        self.refused("something else lies at")
        shutil.rmtree(self.repo / "docs")
        self.write(self.repo, "docs", "a file\n")
        self.refused("something else lies at")

    def test_broken_markers(self):
        self.shared("seed/first.md", "would be written first\n")
        self.shared("section/z.md", "new\n")
        for content in (
            START + "\n",
            END + "\n",
            f"{END}\n{START}\n",
            f"{START}\n{END}\n{START}\n{END}\n",
        ):
            with self.subTest(content=content):
                self.write(self.repo, "z.md", content)
                self.refused("markers of the section")

    def test_two_templates_for_one_file(self):
        for first, second in (
            ("seed", "seed"),
            ("section", "section"),
            ("sync", "seed"),
            ("sync", "section"),
        ):
            with self.subTest(first=first, second=second):
                templates = [
                    self.shared(first + "/a.md", "1\n"),
                    self.own(second + "/a.md", "2\n"),
                ]
                self.refused("two templates")
                for path in templates:
                    path.unlink()


class RollbackTests(EnsureBase):
    def test_a_failed_write_takes_every_file_and_folder_back(self):
        self.shared("section/AGENTS.md", "new\n")
        self.shared("seed/docs/deep/a.md", "a\n")
        self.shared("sync/tool.py", "new\n")
        self.write(self.repo, "AGENTS.md", "# Own\n")
        self.write(self.repo, "tool.py", "old\n").chmod(0o755)
        script = self.plugin / ENSURE / "ensure.py"
        ensure = load(script, "ensure_under_test")
        ctx = bound.runtime_context.resolve(script)
        before = snapshot(self.repo)
        real = os.replace
        for number in (1, 2, 3):
            with self.subTest(write=number):
                seen = []

                def replace(source, target, seen=seen, number=number):
                    seen.append(target)
                    if len(seen) == number:
                        raise OSError("fictional write failure")
                    return real(source, target)

                _, changes = ensure.plan("work", self.repo, [], ctx=ctx)
                with (
                    patch.object(os, "replace", replace),
                    self.assertRaises(ValueError) as caught,
                ):
                    ensure.apply(changes)
                self.assertEqual("ENSURE_WRITE_FAILED", caught.exception.code)
                self.assertEqual(before, snapshot(self.repo))


class ShippedTemplatesTests(unittest.TestCase):
    """What `setup` of this checkout brings into an existing plugin."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()

    def ensure(self, *extra):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / ENSURE / "ensure.py"),
                "--skill",
                "setup",
                "--target",
                str(self.repo),
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return result.stdout.splitlines()

    def test_an_empty_repository_gets_the_instruction_files_an_icon_and_the_runtime(
        self,
    ):
        self.assertEqual(
            [
                *HOME,
                "create AGENTS.md",
                "create CLAUDE.md",
                "create Makefile",
                "create assets/icon.png",
                *DELIVERED,
            ],
            self.ensure("--apply"),
        )
        self.assertTrue(
            (self.repo / "assets/icon.png").read_bytes().startswith(b"\x89PNG\r\n")
        )
        agents = (self.repo / "AGENTS.md").read_text()
        self.assertTrue(agents.startswith("# Working rules\n"))
        self.assertIn("<!-- plugin:plugin-manager -->", agents)
        self.assertIn(
            "`/plugin-manager:skill` (Codex: `$plugin-manager:skill`)", agents
        )
        self.assertIn("`" + RULES[0] + "`", agents)  # an agent finds the rules
        self.assertTrue((self.repo / RULES[0]).is_file())
        self.assertIn("\n@AGENTS.md\n", (self.repo / "CLAUDE.md").read_text())
        makefile = (self.repo / "Makefile").read_text()
        self.assertIn(".DEFAULT_GOAL := help\n", makefile)
        self.assertTrue(
            makefile.endswith(
                "\n\n# plugin:plugin-manager\n-include .plugins/*/make.mk\n# /plugin:plugin-manager\n"
            )
        )
        self.assertEqual([], self.ensure())

    def test_own_instruction_files_get_only_the_section(self):
        (self.repo / "AGENTS.md").write_text("# Own rules\n")
        (self.repo / "CLAUDE.md").write_text("own\n")
        (self.repo / "assets").mkdir()
        (self.repo / "assets/icon.png").write_bytes(b"own icon")
        self.assertEqual(
            [*HOME, "section AGENTS.md", "create Makefile", *DELIVERED],
            self.ensure("--apply"),
        )
        self.assertEqual(b"own icon", (self.repo / "assets/icon.png").read_bytes())
        self.assertTrue(
            (self.repo / "AGENTS.md").read_text().startswith("# Own rules\n\n<!--")
        )
        self.assertEqual("own\n", (self.repo / "CLAUDE.md").read_text())

    def test_the_rules_can_be_created_on_their_own(self):
        """The one step setup takes without asking, when only the rules are missing."""
        self.assertEqual(RULED, self.ensure("--only", RULES_FOLDER, "--apply"))
        self.assertEqual(
            [RULES_FOLDER],
            sorted(
                p.relative_to(self.repo).as_posix()
                for p in self.repo.glob(".plugins/*/*")
            ),
        )
        self.assertEqual([".plugins"], [p.name for p in self.repo.iterdir()])

    def test_the_make_targets_can_be_created_on_their_own(self):
        """The one step setup takes without asking, when only they are missing."""
        only = ("--only", MAKE_FILE, "--only", TOOLS_FOLDER, "--only", "Makefile")
        self.assertEqual(
            ["create " + MAKE_FILE, *MADE, "create Makefile"],
            self.ensure(*only, "--apply"),
        )
        self.assertEqual(
            [".plugins", "Makefile"], sorted(p.name for p in self.repo.iterdir())
        )

    def test_a_changed_rule_is_only_replaced_by_apply_and_an_own_rule_stays(self):
        self.ensure("--apply")
        changed = self.repo / RULES[0]
        changed.write_text("own wording\n")
        own = self.repo / RULES_FOLDER / "own.md"
        own.write_text("own rule\n")
        self.assertEqual(["update " + RULES[0]], self.ensure())
        self.assertEqual("own wording\n", changed.read_text())  # asked again next time
        self.assertEqual(["update " + RULES[0]], self.ensure("--apply"))
        self.assertEqual("own rule\n", own.read_text())


if __name__ == "__main__":
    unittest.main()

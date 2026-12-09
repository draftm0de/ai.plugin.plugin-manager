"""R62: skill adds a skill to a plugin repository and changes the description of one; fictional repositories only."""

import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from tests.support import bound
from tests.support.bound import Bound
from tests.support.workflow_fixture import ROOT, WorkflowFixture, flow

SKILL = ROOT / "skills/skill/scripts/skill.py"


def snapshot(root):
    """Every file with its bytes and every folder or link, Git internals apart."""
    return {
        str(p.relative_to(root)): p.read_bytes() if p.is_file() and not p.is_symlink() else None
        for p in sorted(root.rglob("*"))
        if ".git" not in p.relative_to(root).parts
    }


def run(*arguments):
    return subprocess.run(
        [sys.executable, "-B", str(SKILL), *map(str, arguments)], capture_output=True, text=True
    )


class SkillBase(WorkflowFixture, unittest.TestCase):
    """A freshly created plugin; it has exactly one skill, the skeleton one, and no command file."""

    def setUp(self):
        super().setUp()
        self.create()
        self.first = next((self.plugin / "skills").glob("*/SKILL.md")).parent.name

    def done(self, *arguments):
        result = run(*arguments)
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        return json.loads(result.stdout)

    def add(self, name="count-words", description="Count the words of a fictional text."):
        return self.done("add", "--root", self.plugin, "--name", name, "--description", description)

    def text(self, relative):
        return (self.plugin / relative).read_text(encoding="utf-8")


class AddTests(SkillBase):
    def test_a_new_skill_gets_its_three_files_and_the_answer_names_them(self):
        result = self.add()
        entry = self.text("skills/count-words/SKILL.md")
        self.assertTrue(
            entry.startswith(
                "---\nname: count-words\ndescription: Count the words of a fictional text.\n---\n"
            ),
            entry,
        )
        self.assertIn("# count-words (`/new-plugin:count-words`)", entry)
        self.assertEqual(
            ["Read first", "Start", "Steps", "Boundaries", "Messages"],
            [line[3:] for line in entry.splitlines() if line.startswith("## ")],
        )
        self.assertNotIn("{{", entry)
        self.assertEqual({}, json.loads(self.text("skills/count-words/requires.json")))
        self.assertIn(
            "${CLAUDE_PLUGIN_ROOT}/skills/count-words/SKILL.md",
            self.text("commands/count-words.md"),
        )
        for name in (
            "skills/count-words/SKILL.md",
            "skills/count-words/requires.json",
            "commands/count-words.md",
        ):
            self.assertIn(name, result["result_message"])

    def test_the_new_skill_refers_only_to_files_the_repository_has(self):
        self.add()
        entry = self.plugin / "skills/count-words/SKILL.md"
        referred = [part for part in entry.read_text().split("`") if part.startswith("../")]
        self.assertIn("../_shared/references/operator-language.md", referred)
        for relative in referred:
            self.assertTrue((entry.parent / relative).is_file(), relative)

    def test_a_missing_file_is_not_referred_to(self):
        (self.plugin / "docs/standards/messages.md").unlink()
        self.add()
        self.assertNotIn("messages.md", self.text("skills/count-words/SKILL.md"))

    def test_the_command_files_the_other_skills_lack_are_added_and_existing_ones_stay(self):
        self.assertFalse((self.plugin / "commands").exists())
        result = self.add()
        self.assertEqual(
            {"count-words.md", self.first + ".md"},
            {p.name for p in (self.plugin / "commands").glob("*.md")},
        )
        self.assertIn("commands/%s.md" % self.first, result["result_message"])
        (self.plugin / ("commands/%s.md" % self.first)).write_text("own command\n")
        self.add("sort-words", "Sort the words of a fictional text.")
        self.assertEqual("own command\n", self.text("commands/%s.md" % self.first))

    def test_a_description_that_needs_quotes_is_read_back_unchanged(self):
        description = 'Count words: "fictional" ones # only'
        self.add(description=description)
        listed = {
            s["name"]: s["description"] for s in self.done("list", "--root", self.plugin)["skills"]
        }
        self.assertEqual(description, listed["count-words"])
        self.assertIn(
            "description: " + json.dumps(description), self.text("commands/count-words.md")
        )

    def test_a_description_over_several_lines_becomes_one(self):
        self.add(description="Count the words\nof a text.")
        self.assertIn(
            "\ndescription: Count the words of a text.\n",
            self.text("skills/count-words/SKILL.md"),
        )

    def test_the_new_skill_passes_the_structure_and_convention_check_of_the_plugin(self):
        self.add()
        for check in ("structure", "conventions"):
            with self.subTest(check=check):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(self.plugin / "scripts/verify" / (check + ".py")),
                        "--source",
                        str(self.plugin),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)


class ListTests(SkillBase):
    def test_list_answers_with_name_and_description_only_and_writes_nothing(self):
        self.add()
        before = snapshot(self.plugin)
        result = self.done("list", "--root", self.plugin)
        self.assertEqual(["skills"], list(result))
        self.assertEqual(sorted(["count-words", self.first]), [s["name"] for s in result["skills"]])
        for skill in result["skills"]:
            self.assertEqual(["name", "description"], list(skill))
        self.assertIn(
            {"name": "count-words", "description": "Count the words of a fictional text."},
            result["skills"],
        )
        self.assertEqual(before, snapshot(self.plugin))


class DescribeTests(SkillBase):
    def describe(self, *extra):
        return self.done(
            "describe",
            "--root",
            self.plugin,
            "--name",
            "count-words",
            "--description",
            "Count fictional words.",
            *extra,
        )

    def test_only_the_description_of_skill_and_command_changes(self):
        self.add()
        before = snapshot(self.plugin)
        result = self.describe()
        after = snapshot(self.plugin)
        changed = {name for name in after if after[name] != before.get(name)}
        self.assertEqual({"skills/count-words/SKILL.md", "commands/count-words.md"}, changed)
        self.assertEqual(set(before), set(after))
        for name in changed:
            self.assertEqual(
                before[name].replace(
                    b"Count the words of a fictional text.", b"Count fictional words."
                ),
                after[name],
            )
        self.assertEqual("Count the words of a fictional text.", result["from"])

    def test_a_dry_run_asks_with_both_files_and_writes_nothing(self):
        self.add()
        before = snapshot(self.plugin)
        result = self.describe("--dry-run", "--message-language", "de")
        self.assertIn("skills/count-words/SKILL.md", result["write_request"])
        self.assertIn("commands/count-words.md", result["write_request"])
        self.assertIn("/plugin-manager:skill", result["write_declined"])
        self.assertEqual(before, snapshot(self.plugin))

    def test_a_skill_without_a_command_file_gets_none(self):
        self.done(
            "describe", "--root", self.plugin, "--name", self.first, "--description", "Changed."
        )
        self.assertIn("\ndescription: Changed.\n", self.text("skills/%s/SKILL.md" % self.first))
        self.assertFalse((self.plugin / "commands").exists())

    def test_a_description_over_several_lines_is_replaced_as_a_whole(self):
        entry = self.plugin / ("skills/%s/SKILL.md" % self.first)
        entry.write_text(
            "---\nname: %s\ndescription: >\n  Old first line\n  old second line\n---\n# Body\n"
            % self.first
        )
        result = self.done(
            "describe", "--root", self.plugin, "--name", self.first, "--description", "New."
        )
        self.assertEqual("Old first line old second line", result["from"])
        self.assertEqual(
            "---\nname: %s\ndescription: New.\n---\n# Body\n" % self.first, entry.read_text()
        )


class RefusalTests(SkillBase):
    def refused(self, cause, *arguments, root=None):
        root = root or self.plugin
        before = snapshot(self.root)
        result = run(*arguments, "--root", root, "--message-language", "en")
        self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
        self.assertIn("The skill action could not be completed, because", result.stderr)
        self.assertIn(cause, result.stderr)
        self.assertIn("Nothing was changed.", result.stderr)
        self.assertEqual(before, snapshot(self.root))

    def adding(self, name="count-words", description="Count words."):
        return ("add", "--name", name, "--description", description)

    def describing(self, name="count-words", description="Count words."):
        return ("describe", "--name", name, "--description", description)

    def test_a_folder_that_is_no_plugin_repository(self):
        empty = self.root / "empty"
        empty.mkdir()
        for root in (empty, self.market, self.root / "absent"):
            for call in (("list",), self.adding(), self.describing()):
                with self.subTest(root=root.name, call=call[0]):
                    self.refused("is not a plugin repository", *call, root=root)

    def test_an_invalid_plugin_json(self):
        for content in ("{broken", "[]", '{"name": "Not Valid", "description": "x"}', "{}"):
            with self.subTest(content=content):
                (self.plugin / "plugin.json").write_text(content)
                self.refused("is not a plugin repository", *self.adding())

    def test_the_installation_of_the_manager(self):
        self.refused("installation of the running Plugin Manager", "list", root=ROOT / ".")

    def test_an_invalid_name(self):
        for name in ("_shared", "Count", "count_words", "../escape", "-x", "a--b", ""):
            for call in (self.adding(name), self.describing(name)):
                with self.subTest(name=name, call=call[0]):
                    self.refused(
                        "the technical name is not valid",
                        call[0],
                        "--name=" + name,
                        "--description",
                        "x",
                    )

    def test_a_skill_that_already_exists(self):
        self.refused("already exists", *self.adding(self.first))

    def test_a_target_file_that_already_exists(self):
        for relative in (
            "skills/count-words/requires.json",
            "commands/count-words.md",
        ):
            with self.subTest(file=relative):
                path = self.plugin / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("own\n")
                self.refused("already exists", *self.adding())
                path.unlink()

    def test_a_skill_to_change_that_does_not_exist(self):
        self.refused("the skill does not exist", *self.describing("absent"))

    def test_an_empty_description(self):
        for call in (self.adding(description="  \n "), self.describing(self.first, "")):
            with self.subTest(call=call[0]):
                self.refused("the description is empty", *call)

    def test_a_link_in_a_target_path(self):
        outside = self.root / "outside"
        outside.mkdir()
        for relative in ("commands", "skills/count-words"):
            with self.subTest(link=relative):
                link = self.plugin / relative
                link.symlink_to(outside, target_is_directory=True)
                self.refused("is a link or leads through one", *self.adding())
                link.unlink()

    def test_a_linked_command_file_stops_a_change_of_the_description(self):
        (self.plugin / "commands").mkdir()
        (self.plugin / ("commands/%s.md" % self.first)).symlink_to(self.root / "nowhere.md")
        self.refused("is a link or leads through one", *self.describing(self.first))

    def test_another_skill_without_a_description_stops_before_anything_is_written(self):
        (self.plugin / ("skills/%s/SKILL.md" % self.first)).write_text("# no frontmatter\n")
        self.refused("format this version does not read", *self.adding())


class RollbackTests(SkillBase):
    def setUp(self):
        super().setUp()
        self.skill = Bound(
            flow.module(SKILL, "skill_under_test"), bound.runtime_context.resolve(SKILL)
        )

    def failing_at(self, number):
        """os.replace that fails on its `number`th call, as a full disk would, and works otherwise."""
        real, seen = os.replace, []

        def replace(source, target):
            seen.append(target)
            if len(seen) == number:
                raise OSError("fictional write failure")
            return real(source, target)

        return patch.object(os, "replace", replace)

    def test_a_failed_write_while_adding_takes_every_file_and_folder_back(self):
        before = snapshot(self.plugin)
        for number in (1, 2, 3, 4):
            with self.subTest(write=number):
                with self.failing_at(number), self.assertRaises(OSError):
                    self.skill.add(self.plugin, "count-words", "Count words.")
                self.assertEqual(before, snapshot(self.plugin))

    def test_a_failed_write_while_changing_a_description_restores_the_first_file(self):
        self.add()
        before = snapshot(self.plugin)
        with self.failing_at(2), self.assertRaises(OSError):
            self.skill.describe(self.plugin, "count-words", "Count fictional words.")
        self.assertEqual(before, snapshot(self.plugin))


if __name__ == "__main__":
    unittest.main()

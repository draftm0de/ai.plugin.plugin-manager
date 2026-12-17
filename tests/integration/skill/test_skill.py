"""R62: skill adds a skill to a plugin repository and changes the description of one; fictional repositories only."""

import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from tests.support import bound
from tests.support.bound import Bound
from tests.support.standard import SOURCE, STANDARD, refers_to_standard
from tests.support.workflow_fixture import ROOT, WorkflowFixture, load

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
        [sys.executable, "-B", str(SKILL), *map(str, arguments)],
        capture_output=True,
        text=True,
        check=False,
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
    def test_a_new_skill_gets_one_file_no_command_file_and_the_answer_names_it(self):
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
        self.assertIn("skills/count-words/SKILL.md", result["result_message"])
        self.assertFalse((self.plugin / "commands").exists())

    def give(self, relative):
        path = self.plugin / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Fictional rules\n")

    def test_the_new_skill_refers_only_to_files_the_repository_has(self):
        self.give("skills/_shared/references/operator-language.md")
        self.give(".plugins/plugin-manager/rules/general.md")
        self.add()
        entry = self.plugin / "skills/count-words/SKILL.md"
        referred = [part for part in entry.read_text().split("`") if part.startswith("../")]
        self.assertIn("../_shared/references/operator-language.md", referred)
        for relative in referred:
            self.assertTrue((entry.parent / relative).is_file(), relative)

    def test_a_missing_rule_file_is_not_referred_to(self):
        self.add()
        self.assertNotIn("general.md", self.text("skills/count-words/SKILL.md"))

    def test_the_new_skill_refers_to_the_standard_under_read_first_when_the_file_exists(self):
        self.add()
        self.assertTrue(refers_to_standard(self.text("skills/count-words/SKILL.md")))

    def test_the_new_skill_refers_to_the_standard_when_the_plugin_lacks_the_file_and_writes_it(
        self,
    ):
        (self.plugin / STANDARD).unlink()
        result = self.add()
        self.assertTrue(refers_to_standard(self.text("skills/count-words/SKILL.md")))
        self.assertEqual(SOURCE.read_bytes(), (self.plugin / STANDARD).read_bytes())
        self.assertIn(STANDARD, result["result_message"])
        self.assertEqual(
            sorted([STANDARD, "skills/count-words/SKILL.md"]),
            sorted(os.path.relpath(path, self.plugin) for path in result["changed"]),
        )

    def test_an_existing_standard_is_never_overwritten(self):
        own = self.plugin / STANDARD
        own.write_text("# Own text of this fictional plugin\n")
        result = self.add()
        self.assertEqual("# Own text of this fictional plugin\n", own.read_text())
        self.assertEqual(
            ["skills/count-words/SKILL.md"],
            [os.path.relpath(path, self.plugin) for path in result["changed"]],
        )
        self.assertTrue(refers_to_standard(self.text("skills/count-words/SKILL.md")))

    def test_a_standard_that_is_a_link_stops_the_add_and_writes_nothing(self):
        (self.plugin / STANDARD).unlink()
        (self.plugin / STANDARD).symlink_to(self.root / "nowhere.md")
        before = snapshot(self.plugin)
        result = run(
            "add", "--root", self.plugin, "--name", "count-words", "--description", "Count words."
        )
        self.assertEqual(1, result.returncode)
        self.assertEqual(before, snapshot(self.plugin))

    def test_a_description_that_needs_quotes_is_read_back_unchanged(self):
        description = 'Count words: "fictional" ones # only'
        self.add(description=description)
        listed = {
            s["name"]: s["description"] for s in self.done("list", "--root", self.plugin)["skills"]
        }
        self.assertEqual(description, listed["count-words"])
        self.assertIn(
            "description: " + json.dumps(description),
            self.text("skills/count-words/SKILL.md"),
        )

    def test_a_description_over_several_lines_becomes_one(self):
        self.add(description="Count the words\nof a text.")
        self.assertIn(
            "\ndescription: Count the words of a text.\n",
            self.text("skills/count-words/SKILL.md"),
        )

    def test_the_new_skill_passes_the_structure_check(self):
        self.add()
        check = ROOT / "skills/_shared/scripts/verify/structure.py"
        result = subprocess.run(
            [sys.executable, "-B", str(check), "--source", str(self.plugin)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


class ListTests(SkillBase):
    def test_list_answers_with_name_description_and_the_reference_and_writes_nothing(self):
        self.add()
        before = snapshot(self.plugin)
        result = self.done("list", "--root", self.plugin)
        self.assertEqual(["skills"], list(result))
        self.assertEqual(sorted(["count-words", self.first]), [s["name"] for s in result["skills"]])
        for skill in result["skills"]:
            self.assertEqual(["name", "description", "refers_to_standard"], list(skill))
        self.assertIn(
            {
                "name": "count-words",
                "description": "Count the words of a fictional text.",
                "refers_to_standard": True,
            },
            result["skills"],
        )
        self.assertEqual(before, snapshot(self.plugin))


class DescribeTests(SkillBase):
    def add_with_command_file(self):
        """A skill with a command file the repository already had."""
        self.add()
        (self.plugin / "commands").mkdir()
        (self.plugin / "commands/count-words.md").write_text(
            "---\ndescription: Count the words of a fictional text.\n---\nown\n"
        )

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
        self.add_with_command_file()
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
        self.add_with_command_file()
        before = snapshot(self.plugin)
        result = self.describe("--dry-run", "--message-language", "de")
        self.assertIn("skills/count-words/SKILL.md", result["write_request"])
        self.assertIn("commands/count-words.md", result["write_request"])
        self.assertIn("/plugin-manager:skill", result["write_declined"])
        self.assertEqual(before, snapshot(self.plugin))

    def test_a_skill_without_a_command_file_gets_none(self):
        self.done(
            "describe",
            "--root",
            self.plugin,
            "--name",
            self.first,
            "--description",
            "Changed.",
        )
        self.assertIn("\ndescription: Changed.\n", self.text(f"skills/{self.first}/SKILL.md"))
        self.assertFalse((self.plugin / "commands").exists())

    def test_a_description_over_several_lines_is_replaced_as_a_whole(self):
        entry = self.plugin / (f"skills/{self.first}/SKILL.md")
        entry.write_text(
            f"---\nname: {self.first}\ndescription: >\n  Old first line\n  old second line\n---\n# Body\n"
        )
        result = self.done(
            "describe",
            "--root",
            self.plugin,
            "--name",
            self.first,
            "--description",
            "New.",
        )
        self.assertEqual("Old first line old second line", result["from"])
        self.assertEqual(
            f"---\nname: {self.first}\ndescription: New.\n---\n# Body\n",
            entry.read_text(),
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
        for root in (empty, self.root / "absent"):
            for call in (("list",), self.adding(), self.describing()):
                with self.subTest(root=root.name, call=call[0]):
                    self.refused("is not a plugin repository", *call, root=root)

    def test_a_marketplace_is_refused_before_anything_is_listed_or_written(self):  # R62
        for call in (("list",), self.adding(), self.describing()):
            with self.subTest(call[0]):
                self.refused("is a marketplace", *call, root=self.market)

    def test_an_invalid_plugin_json(self):
        for content in (
            "{broken",
            "[]",
            '{"name": "Not Valid", "description": "x"}',
            "{}",
        ):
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

    def test_a_skill_to_change_that_does_not_exist(self):
        self.refused("the skill does not exist", *self.describing("absent"))

    def test_an_empty_description(self):
        for call in (self.adding(description="  \n "), self.describing(self.first, "")):
            with self.subTest(call=call[0]):
                self.refused("the description is empty", *call)

    def test_a_link_in_a_target_path(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.plugin / "skills/count-words").symlink_to(outside, target_is_directory=True)
        self.refused("is a link or leads through one", *self.adding())

    def test_a_linked_command_file_stops_a_change_of_the_description(self):
        (self.plugin / "commands").mkdir()
        (self.plugin / (f"commands/{self.first}.md")).symlink_to(self.root / "nowhere.md")
        self.refused("is a link or leads through one", *self.describing(self.first))


class RollbackTests(SkillBase):
    def setUp(self):
        super().setUp()
        self.skill = Bound(load(SKILL, "skill_under_test"), bound.runtime_context.resolve(SKILL))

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
        with self.failing_at(1), self.assertRaises(OSError):
            self.skill.add(self.plugin, "count-words", "Count words.")
        self.assertEqual(before, snapshot(self.plugin))

    def test_a_failed_write_of_the_skill_takes_the_standard_written_before_it_back(self):
        (self.plugin / STANDARD).unlink()
        before = snapshot(self.plugin)
        with self.failing_at(2), self.assertRaises(OSError):
            self.skill.add(self.plugin, "count-words", "Count words.")
        self.assertEqual(before, snapshot(self.plugin))

    def test_a_failed_write_while_changing_a_description_restores_the_first_file(self):
        self.add()
        (self.plugin / "commands").mkdir()
        (self.plugin / "commands/count-words.md").write_text("---\ndescription: Old.\n---\n")
        before = snapshot(self.plugin)
        with self.failing_at(2), self.assertRaises(OSError):
            self.skill.describe(self.plugin, "count-words", "Count fictional words.")
        self.assertEqual(before, snapshot(self.plugin))


if __name__ == "__main__":
    unittest.main()

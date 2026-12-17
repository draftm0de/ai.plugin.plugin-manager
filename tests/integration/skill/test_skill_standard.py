"""R62/AC7: `skill standard` brings one skill to the communication standard: dry run first, a write only after the yes."""

import difflib
import json
import os
import unittest
from unittest.mock import patch

from tests.integration.skill.test_skill import SKILL, SkillBase, run, snapshot
from tests.support import bound
from tests.support.bound import Bound
from tests.support.standard import ITEM, SOURCE, STANDARD, TOKEN, refers_to_standard
from tests.support.workflow_fixture import load

ENTRY = "skills/old-skill/SKILL.md"
HEAD = "---\nname: old-skill\ndescription: A fictional old skill.\n---\n\n# old-skill\n\n"
NEW = f"- {ITEM}\n"
SECTION = "## Read first\n\n"


def only_inserted(test, before, after):
    """Removing the inserted lines of `after` gives the bytes of `before` (a missing final newline is the added one)."""
    base = before if before.endswith(b"\n") or not before else before + b"\n"
    lines = base.decode().splitlines(keepends=True)
    operations = difflib.SequenceMatcher(
        a=lines, b=after.decode().splitlines(keepends=True), autojunk=False
    ).get_opcodes()
    test.assertLessEqual({tag for tag, *_ in operations}, {"equal", "insert"})
    kept = "".join(
        "".join(lines[start:end]) for tag, start, end, _, _ in operations if tag == "equal"
    )
    test.assertEqual(base.decode(), kept)


class StandardBase(SkillBase):
    def write(self, text, relative=ENTRY):
        path = self.plugin / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
        return path

    def standard(self, *extra, name="old-skill"):
        return self.done("standard", "--root", self.plugin, "--name", name, *extra)

    def dry(self, name="old-skill"):
        return self.standard("--dry-run", "--message-language", "en", name=name)

    def refuse(self, *extra, name="old-skill"):
        before = snapshot(self.plugin)
        result = run("standard", "--root", self.plugin, "--name", name, *extra)
        self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
        self.assertEqual(before, snapshot(self.plugin))
        return result.stderr

    def migrated(self, text, expected, *, missing_standard=False):
        """The three calls of the flow: dry run (writes nothing), the write, and a second run (changes nothing)."""
        path = self.write(text)
        if missing_standard:
            (self.plugin / STANDARD).unlink()
        before = snapshot(self.plugin)
        dry = self.dry()
        self.assertEqual(before, snapshot(self.plugin))
        self.assertEqual([], dry["changed"])
        self.assertIn(ENTRY, dry["write_request"])
        self.assertIn(f"{ENTRY} (change)", dry["write_request"])
        self.assertEqual(missing_standard, STANDARD in dry["write_request"])
        written = self.standard("--message-language", "en")
        after = path.read_bytes()
        self.assertEqual(expected, after.decode())
        only_inserted(self, text.encode() if isinstance(text, str) else text, after)
        self.assertTrue(refers_to_standard(after.decode()))
        self.assertIn(ENTRY, written["result_message"])
        again = self.standard("--message-language", "en")
        self.assertEqual(
            ([], None), (again["changed"], again["result_message"]), "a second run changes nothing"
        )
        self.assertIsNone(self.dry()["write_request"])
        self.assertEqual(after, path.read_bytes())


class NoSectionTests(StandardBase):
    def test_the_section_goes_before_the_first_other_second_level_heading(self):
        self.migrated(
            HEAD + "Intro.\n\n## Start\n\ntext\n",
            HEAD + f"Intro.\n\n{SECTION}{NEW}\n## Start\n\ntext\n",
        )

    def test_the_section_goes_to_the_end_when_there_is_no_other_heading(self):
        self.migrated(HEAD + "Intro.\n", HEAD + f"Intro.\n\n{SECTION}{NEW}")

    def test_a_missing_final_newline_is_added_before_the_inserted_lines(self):
        self.migrated(HEAD + "Intro.", HEAD + f"Intro.\n\n{SECTION}{NEW}")

    def test_the_file_with_crlf_gets_crlf_lines(self):
        text = HEAD.replace("\n", "\r\n") + "## Start\r\n"
        self.migrated(
            text, HEAD.replace("\n", "\r\n") + f"## Read first\r\n\r\n- {ITEM}\r\n\r\n## Start\r\n"
        )


class SectionTests(StandardBase):
    def test_the_line_goes_to_the_end_of_the_list_and_own_content_stays(self):
        self.migrated(
            HEAD + f"{SECTION}- `../own.md` for own rules.\n\nOwn closing words.\n\n## Start\n",
            HEAD
            + f"{SECTION}- `../own.md` for own rules.\n{NEW}\nOwn closing words.\n\n## Start\n",
        )

    def test_the_line_goes_after_the_last_content_when_the_section_has_no_list(self):
        self.migrated(
            HEAD + f"{SECTION}Own words, no list.\n\n## Start\n",
            HEAD + f"{SECTION}Own words, no list.\n\n{NEW}\n## Start\n",
        )

    def test_an_empty_section_at_the_end_without_final_newline(self):
        self.migrated(HEAD + "## Read first", HEAD + f"## Read first\n\n{NEW}")

    def test_a_list_at_the_end_without_final_newline(self):
        self.migrated(HEAD + f"{SECTION}- a", HEAD + f"{SECTION}- a\n{NEW}")


class FileTests(StandardBase):
    def test_a_missing_standard_is_the_only_change_when_the_skill_refers_to_it_correctly(self):
        text = HEAD + f"{SECTION}- `{TOKEN}` own words.\n"
        path = self.write(text)
        (self.plugin / STANDARD).unlink()
        dry = self.dry()
        self.assertIn(f"{STANDARD} (create)", dry["write_request"])
        self.assertNotIn(ENTRY, dry["write_request"])
        self.assertFalse((self.plugin / STANDARD).exists())
        result = self.standard("--message-language", "en")
        self.assertEqual([STANDARD], [os.path.relpath(p, self.plugin) for p in result["changed"]])
        self.assertEqual(SOURCE.read_bytes(), (self.plugin / STANDARD).read_bytes())
        self.assertEqual(text.encode(), path.read_bytes())
        again = self.standard()
        self.assertEqual(([], None), (again["changed"], again["result_message"]))
        self.assertIsNone(self.dry()["write_request"])

    def test_a_missing_standard_and_a_missing_line_are_written_together(self):
        self.migrated(
            HEAD + "Intro.\n",
            HEAD + f"Intro.\n\n{SECTION}{NEW}",
            missing_standard=True,
        )
        self.assertEqual(SOURCE.read_bytes(), (self.plugin / STANDARD).read_bytes())

    def test_an_existing_standard_is_never_touched_whatever_it_holds(self):
        own = self.plugin / STANDARD
        for content in (b"standard-version: 0\nold\n", b"own text\n", SOURCE.read_bytes() + b"x"):
            with self.subTest(content=content):
                own.write_bytes(content)
                self.write(HEAD + "Intro.\n")
                self.standard()
                self.assertEqual(content, own.read_bytes())

    def test_a_skill_that_refers_to_the_standard_with_the_file_there_is_neither_planned_nor_written(
        self,
    ):
        self.write(HEAD + f"{SECTION}- `{TOKEN}` own words.\n")
        before = snapshot(self.plugin)
        dry = self.dry()
        self.assertIsNone(dry["write_request"])
        result = self.standard()
        self.assertEqual(([], None), (result["changed"], result["result_message"]))
        self.assertEqual(before, snapshot(self.plugin))

    def test_only_the_named_skill_changes(self):
        self.write(HEAD)
        other = self.write(HEAD.replace("old-skill", "other-skill"), "skills/other-skill/SKILL.md")
        before = other.read_bytes()
        self.standard()
        self.assertEqual(before, other.read_bytes())

    def test_the_answer_of_the_dry_run_names_how_to_decline(self):
        self.write(HEAD)
        self.assertIn("/plugin-manager:skill", self.dry()["write_declined"])


class ListTests(StandardBase):
    def test_the_list_shows_which_skills_do_not_refer_to_the_standard_yet(self):
        self.write(HEAD)
        self.write(
            HEAD.replace("old-skill", "right-skill") + f"{SECTION}- `{TOKEN}` own words.\n",
            "skills/right-skill/SKILL.md",
        )
        self.write(
            HEAD.replace("old-skill", "wrong-skill") + f"## Start\n\n- `{TOKEN}`\n",
            "skills/wrong-skill/SKILL.md",
        )
        listed = {
            s["name"]: s["refers_to_standard"]
            for s in self.done("list", "--root", self.plugin)["skills"]
        }
        self.assertEqual(
            {self.first: True, "old-skill": False, "right-skill": True, "wrong-skill": False},
            listed,
        )
        before = snapshot(self.plugin)
        self.standard()
        listed = {
            s["name"]: s["refers_to_standard"]
            for s in self.done("list", "--root", self.plugin)["skills"]
        }
        self.assertTrue(listed["old-skill"])
        self.assertNotEqual(before, snapshot(self.plugin))


class RefusalTests(StandardBase):
    def test_a_file_that_is_no_skill_is_refused_and_nothing_is_written(self):
        for text in (
            b"# No frontmatter\n\nText.\n",
            b"---\nname: old-skill\n---\n\n# Without description\n",
            b"---\nname: old-skill\ndescription:\n---\n",
            b"---\nname: old-skill\ndescription: Not UTF-8 \xff\xfe\n---\n",
            b"",
        ):
            with self.subTest(text=text):
                self.write(text)
                (self.plugin / STANDARD).unlink(missing_ok=True)
                err = self.refuse("--message-language", "en")
                self.assertIn("Nothing was changed.", err)
                self.refuse("--dry-run", "--message-language", "en")

    def test_a_skill_that_does_not_exist_is_refused(self):
        self.assertIn("the skill does not exist", self.refuse("--message-language", "en"))

    def test_a_skill_file_that_is_a_link_is_refused(self):
        target = self.root / "elsewhere.md"
        target.write_text(HEAD)
        (self.plugin / "skills/old-skill").mkdir()
        (self.plugin / ENTRY).symlink_to(target)
        self.assertIn("is a link or leads through one", self.refuse("--message-language", "en"))
        self.assertEqual(HEAD, target.read_text())

    def test_a_skill_folder_that_is_a_link_is_refused(self):
        outside = self.root / "outside"
        (outside).mkdir()
        (outside / "SKILL.md").write_text(HEAD)
        (self.plugin / "skills/old-skill").symlink_to(outside, target_is_directory=True)
        self.assertIn("is a link or leads through one", self.refuse("--message-language", "en"))
        self.assertEqual(HEAD, (outside / "SKILL.md").read_text())

    def test_a_standard_that_is_a_link_stops_everything(self):
        self.write(HEAD)
        (self.plugin / STANDARD).unlink()
        (self.plugin / STANDARD).symlink_to(self.root / "nowhere.md")
        self.refuse()
        self.refuse("--dry-run")

    def test_a_marketplace_the_manager_and_an_invalid_name_are_refused(self):
        for root, name in (
            (self.market, "old-skill"),
            (self.plugin, "_shared"),
            (self.plugin, "A b"),
        ):
            with self.subTest(root=root.name, name=name):
                result = run("standard", "--root", root, "--name", name)
                self.assertEqual((1, ""), (result.returncode, result.stdout))

    def test_the_flag_description_is_not_accepted(self):
        self.write(HEAD)
        result = run("standard", "--root", self.plugin, "--name", "old-skill", "--description", "x")
        self.assertNotEqual(0, result.returncode)


class RollbackTests(StandardBase):
    def setUp(self):
        super().setUp()
        self.skill = Bound(load(SKILL, "skill_under_test"), bound.runtime_context.resolve(SKILL))

    def test_a_failed_write_takes_the_standard_and_the_skill_file_back(self):
        self.write(HEAD + "Intro.\n")
        (self.plugin / STANDARD).unlink()
        before = snapshot(self.plugin)
        real, seen = os.replace, []

        def replace(source, target):
            seen.append(target)
            if len(seen) == 2:
                raise OSError("fictional write failure")
            return real(source, target)

        with patch.object(os, "replace", replace), self.assertRaises(OSError):
            self.skill.standard(self.plugin, "old-skill")
        self.assertEqual(2, len(seen), "both files in one transaction")
        self.assertEqual(before, snapshot(self.plugin))


class JsonTests(StandardBase):
    def test_the_answers_name_the_command_and_the_skill(self):
        self.write(HEAD)
        dry = self.dry()
        self.assertEqual(("standard", "old-skill"), (dry["action"], dry["skill"]))
        written = self.standard()
        self.assertEqual(
            ("standard", "old-skill", False),
            (written["action"], written["skill"], written["published"]),
        )
        json.dumps(written)


if __name__ == "__main__":
    unittest.main()

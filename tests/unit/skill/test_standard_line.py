"""AC7 (b) to (d): where the line that names the standard goes, and that nothing else of the SKILL.md changes."""

import unittest

from tests.support.standard import ITEM, TOKEN, refers_to_standard, with_standard_line

HEAD = "---\nname: x\ndescription: A fictional skill.\n---\n\n# x\n\n"
NEW = f"- {ITEM}\n"
SECTION = "## Read first\n\n"


class Insertion(unittest.TestCase):
    def added(self, text, expected):
        self.assertEqual(expected, with_standard_line(text, ITEM))
        self.assertTrue(refers_to_standard(expected))
        self.assertIsNone(with_standard_line(expected, ITEM), "a second run changes nothing")


class NoSection(Insertion):
    def test_a_new_section_goes_before_the_first_other_second_level_heading(self):
        self.added(
            HEAD + "Intro.\n\n## Start\n\ntext\n\n## Steps\n",
            HEAD + f"Intro.\n\n{SECTION}{NEW}\n## Start\n\ntext\n\n## Steps\n",
        )

    def test_a_heading_without_a_blank_line_before_it_gets_one(self):
        self.added(
            HEAD + "Intro.\n## Start\n",
            HEAD + f"Intro.\n\n{SECTION}{NEW}\n## Start\n",
        )

    def test_the_section_stands_at_the_end_when_there_is_no_other_heading(self):
        self.added(HEAD + "Intro.\n", HEAD + f"Intro.\n\n{SECTION}{NEW}")
        self.added(HEAD + "Intro.\n\n\n", HEAD + f"Intro.\n\n\n{SECTION}{NEW}")

    def test_a_missing_final_newline_is_added_first(self):
        self.added(HEAD + "Intro.", HEAD + f"Intro.\n\n{SECTION}{NEW}")
        self.added(
            "---\nname: x\ndescription: d\n---",
            f"---\nname: x\ndescription: d\n---\n\n{SECTION}{NEW}",
        )

    def test_only_a_second_level_heading_outside_fences_and_frontmatter_counts(self):
        self.added(
            "---\nname: x\ndescription: d\n## Not a heading\n---\n# x\n### Deep\n\n```\n## In fence\n```\n\n## Real\n",
            f"---\nname: x\ndescription: d\n## Not a heading\n---\n# x\n### Deep\n\n```\n## In fence\n```\n\n{SECTION}{NEW}\n## Real\n",
        )

    def test_a_heading_that_only_looks_like_the_section_does_not_count(self):
        for heading in ("### Read first", "# Read first"):
            with self.subTest(heading=heading):
                self.added(
                    HEAD + f"{heading}\n\n- own\n",
                    HEAD + f"{heading}\n\n- own\n\n{SECTION}{NEW}",
                )
        for heading in ("## Read First", "## Read first now"):
            with self.subTest(heading=heading):
                self.added(
                    HEAD + f"{heading}\n\n- own\n",
                    HEAD + f"{SECTION}{NEW}\n{heading}\n\n- own\n",
                )

    def test_the_line_endings_of_the_file_are_kept(self):
        text = "---\r\nname: x\r\ndescription: d\r\n---\r\n\r\n# x\r\n\r\n## Start\r\n"
        self.assertEqual(
            "---\r\nname: x\r\ndescription: d\r\n---\r\n\r\n# x\r\n\r\n"
            f"## Read first\r\n\r\n- {ITEM}\r\n\r\n## Start\r\n",
            with_standard_line(text, ITEM),
        )
        self.assertEqual(
            "---\r\nname: x\r\ndescription: d\r\n---\r\n\r\ntext\r\n\r\n"
            f"## Read first\r\n\r\n- {ITEM}\r\n",
            with_standard_line("---\r\nname: x\r\ndescription: d\r\n---\r\n\r\ntext", ITEM),
        )


class SectionWithoutTheLine(Insertion):
    def test_the_line_ends_the_list_of_the_section(self):
        self.added(
            HEAD + f"{SECTION}- `../a.md` for a.\n- `../b.md` for b.\n\n## Start\n",
            HEAD + f"{SECTION}- `../a.md` for a.\n- `../b.md` for b.\n{NEW}\n## Start\n",
        )

    def test_the_marker_and_indent_of_the_list_are_followed(self):
        self.added(
            HEAD + f"{SECTION}* a\n* b\n",
            HEAD + f"{SECTION}* a\n* b\n* {ITEM}\n",
        )
        self.added(
            HEAD + f"{SECTION}1. a\n2. b\n",
            HEAD + f"{SECTION}1. a\n2. b\n3. {ITEM}\n",
        )
        self.added(
            HEAD + f"{SECTION}  - a\n  - b\n",
            HEAD + f"{SECTION}  - a\n  - b\n  - {ITEM}\n",
        )

    def test_a_list_item_with_more_lines_is_passed_as_a_whole(self):
        self.added(
            HEAD
            + f"{SECTION}- a\n  and more\n\n  - nested\n- b first line\ncontinued lazily\n  - nested b\n\nOwn closing words.\n",
            HEAD
            + f"{SECTION}- a\n  and more\n\n  - nested\n- b first line\ncontinued lazily\n  - nested b\n{NEW}\nOwn closing words.\n",
        )

    def test_a_loose_list_stays_loose(self):
        self.added(
            HEAD + f"{SECTION}- a\n\n- b\n\n## Start\n",
            HEAD + f"{SECTION}- a\n\n- b\n\n{NEW}\n## Start\n",
        )

    def test_the_last_list_of_the_section_is_meant_and_a_list_in_a_fence_is_none(self):
        self.added(
            HEAD + f"{SECTION}```\n- in fence\n```\n\n- a\n\nWords.\n",
            HEAD + f"{SECTION}```\n- in fence\n```\n\n- a\n{NEW}\nWords.\n",
        )
        self.added(
            HEAD + f"{SECTION}```\n- in fence\n```\n\n## Start\n",
            HEAD + f"{SECTION}```\n- in fence\n```\n\n{NEW}\n## Start\n",
        )

    def test_a_section_without_list_gets_the_line_after_its_last_content(self):
        self.added(
            HEAD + f"{SECTION}Own words.\n\nMore own words.\n\n\n## Start\n",
            HEAD + f"{SECTION}Own words.\n\nMore own words.\n\n{NEW}\n\n## Start\n",
        )
        self.added(
            HEAD + f"{SECTION}Own words.\n## Start\n",
            HEAD + f"{SECTION}Own words.\n\n{NEW}\n## Start\n",
        )

    def test_an_empty_section_gets_the_line_below_its_heading(self):
        self.added(HEAD + "## Read first\n\n## Start\n", HEAD + f"{SECTION}{NEW}\n## Start\n")
        self.added(HEAD + "## Read first\n## Start\n", HEAD + f"## Read first\n\n{NEW}\n## Start\n")
        self.added(HEAD + "## Read first\n", HEAD + f"## Read first\n\n{NEW}")

    def test_a_missing_final_newline_is_added_first(self):
        self.added(HEAD + f"{SECTION}- a", HEAD + f"{SECTION}- a\n{NEW}")
        self.added(HEAD + f"{SECTION}Own words.", HEAD + f"{SECTION}Own words.\n\n{NEW}")
        self.added(HEAD + "## Read first", HEAD + f"## Read first\n\n{NEW}")

    def test_the_first_section_is_the_one_that_gets_the_line(self):
        self.added(
            HEAD + f"{SECTION}- a\n\n## Read first\n\n- b\n",
            HEAD + f"{SECTION}- a\n{NEW}\n## Read first\n\n- b\n",
        )

    def test_the_line_in_the_crlf_file_has_crlf(self):
        self.assertEqual(
            f"## Read first\r\n\r\n- a\r\n- {ITEM}\r\n\r\n## Start\r\n",
            with_standard_line("## Read first\r\n\r\n- a\r\n\r\n## Start\r\n", ITEM),
        )


class LineIsThere(unittest.TestCase):
    def test_nothing_is_planned_when_the_section_names_the_standard(self):
        for text in (
            HEAD + f"{SECTION}- `{TOKEN}` own words.\n",
            HEAD + f"{SECTION}Text with `{TOKEN}` inside.\n\n## Start\n",
            HEAD + f"{SECTION}- a\n- {ITEM}\n- b\n",
            HEAD + f"{SECTION}- {ITEM}",
        ):
            with self.subTest(text=text):
                self.assertIsNone(with_standard_line(text, ITEM))

    def test_the_token_elsewhere_does_not_count(self):
        text = HEAD + f"{SECTION}- a\n\n## Start\n\n- {ITEM}\n"
        self.assertIsNotNone(with_standard_line(text, ITEM))


if __name__ == "__main__":
    unittest.main()

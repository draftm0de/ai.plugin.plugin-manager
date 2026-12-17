"""AC3: what "refers to the standard" means: the path token stands in the section `## Read first`, outside fences."""

import unittest

from tests.support.standard import TOKEN, refers_to_standard

LINE = f"- `{TOKEN}` for how to talk.\n"


class ReferenceTests(unittest.TestCase):
    def test_the_token_in_the_section_counts(self):
        self.assertTrue(refers_to_standard(f"# T\n\n## Read first\n\n{LINE}\n## Start\n"))

    def test_a_deeper_heading_stays_in_the_section(self):
        self.assertTrue(refers_to_standard(f"# T\n\n## Read first\n\n### Detail\n\n{LINE}"))

    def test_the_token_at_the_end_without_a_final_newline_counts(self):
        self.assertTrue(refers_to_standard(f"## Read first\n\n{LINE}".rstrip("\n")))

    def test_the_token_in_another_section_or_before_it_does_not_count(self):
        self.assertFalse(refers_to_standard(f"# T\n\n## Start\n\n{LINE}\n## Read first\n\nnone\n"))
        self.assertFalse(refers_to_standard(f"# T\n{LINE}\n## Read first\n\nnone\n"))
        self.assertFalse(refers_to_standard(f"## Read first\n\nnone\n\n## Start\n\n{LINE}"))

    def test_only_the_exact_second_level_heading_counts(self):
        for heading in (
            "### Read first",
            "# Read first",
            "## Read First",
            "## Read first now",
            "##  Read first",
            " ## Read first",
        ):
            with self.subTest(heading=heading):
                self.assertFalse(refers_to_standard(f"{heading}\n\n{LINE}"))

    def test_the_token_inside_a_code_fence_does_not_count(self):
        for fence in ("```", "~~~", "````"):
            with self.subTest(fence=fence):
                self.assertFalse(refers_to_standard(f"## Read first\n\n{fence}\n{LINE}{fence}\n"))

    def test_a_fence_hides_a_heading_and_ends_with_its_own_kind_of_line(self):
        self.assertTrue(
            refers_to_standard(f"## Read first\n\n```\n## Start\n```\n\n{LINE}"),
            "a heading inside a fence does not end the section",
        )
        self.assertFalse(refers_to_standard(f"## Read first\n\n```\n~~~\n{LINE}```\n"))
        self.assertTrue(refers_to_standard(f"## Read first\n\n```\ncode\n```\n{LINE}"))

    def test_a_heading_like_line_inside_a_fence_does_not_open_the_section(self):
        self.assertFalse(refers_to_standard(f"```\n## Read first\n{LINE}```\n"))

    def test_other_tokens_do_not_count(self):
        self.assertFalse(
            refers_to_standard("## Read first\n\n- `../_shared/references/other.md`\n")
        )
        self.assertFalse(refers_to_standard(""))


if __name__ == "__main__":
    unittest.main()

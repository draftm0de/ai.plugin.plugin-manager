"""AC2, AC5 and the SKILL.md part of AC11: one source of the communication standard, its copy, its text and the
references of the five skills of the Manager. Structure checks of the repository's own files only."""

import re
import unittest

from tests.support.standard import COPY, SOURCE, TOKEN, refers_to_standard
from tests.support.workflow_fixture import ROOT

# AC5: what the standard must not name. Capitalised names are no hit in lower case (the common word stays free); the
# tools in lower case are a hit inside code quotes.
NAMES = re.compile(
    r"\b(Claude|Codex|Anthropic|OpenAI|ChatGPT|GPT|Copilot|Gemini|Cursor|Windsurf|Git|GitHub|GitLab|Python|"
    r"Make|Bash|Shell|Node|JavaScript|npm|pip|Slack|Jira|Plugin Manager|Coding Agent)\b"
)
PRODUCTS = re.compile(r"\b(plugin manager|coding agent)\b", re.IGNORECASE)
TOOLS = {
    "claude",
    "codex",
    "git",
    "github",
    "gh",
    "python",
    "python3",
    "make",
    "pip",
    "npm",
    "node",
    "bash",
    "sh",
    "pytest",
    "ruff",
    "ensure",
    "messages",
}
CALL_FORM = re.compile(r"(?:^|[\s(\"'`])[/$][A-Za-z]")
PATH = re.compile(r"\S*/\S*|\.\./|\b[\w-]+\.(?:md|py|json|toml|txt|sh|yml|yaml)\b")
CODE = re.compile(r"`+([^`]*)`+")
MARKER = re.compile(r"^standard-version:", re.MULTILINE)
SKILLS = ("setup", "docs", "modify", "skill", "verify")


def carriers():
    """The files below skills/ that hold the line `standard-version:` at a line start within their first five lines."""
    found = []
    for path in sorted((ROOT / "skills").rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        try:
            head = path.read_text(encoding="utf-8").splitlines()[:5]
        except (UnicodeError, OSError):
            continue
        if any(line.startswith("standard-version:") for line in head):
            found.append(path.relative_to(ROOT).as_posix())
    return found


class SourceAndCopyTests(unittest.TestCase):
    def test_the_copy_equals_the_source_byte_for_byte(self):
        self.assertEqual(SOURCE.read_bytes(), COPY.read_bytes())

    def test_exactly_the_source_and_its_copy_carry_the_version_line(self):
        self.assertEqual(
            [
                "skills/_shared/references/style.md",
                "skills/setup/templates/sync/skills/_shared/references/style.md",
            ],
            carriers(),
        )

    def test_the_source_names_its_version_once_within_the_first_five_lines(self):
        head = SOURCE.read_text(encoding="utf-8").splitlines()[:5]
        lines = [line for line in head if line.startswith("standard-version:")]
        self.assertEqual(1, len(lines))
        self.assertRegex(lines[0], r"^standard-version: [1-9][0-9]*$")
        self.assertEqual(1, len(MARKER.findall(SOURCE.read_text(encoding="utf-8"))))


class StandardAloneTests(unittest.TestCase):
    """AC5: a structure check; it proves no dialogue behaviour."""

    def setUp(self):
        self.text = SOURCE.read_text(encoding="utf-8")

    def test_no_name_of_a_host_product_or_tool(self):
        self.assertEqual([], NAMES.findall(self.text))
        self.assertEqual([], PRODUCTS.findall(self.text))

    def test_no_tool_or_module_name_in_a_code_quote(self):
        quoted = {
            word.lower() for span in CODE.findall(self.text) for word in re.findall(r"\w+", span)
        }
        self.assertEqual(set(), quoted & TOOLS)

    def test_no_call_form_with_a_slash_or_dollar_prefix(self):
        self.assertEqual([], CALL_FORM.findall(self.text))

    def test_no_path_outside_the_file(self):
        self.assertEqual([], PATH.findall(self.text))

    def test_the_checks_do_find_what_they_look_for(self):
        sample = "Run `make` in GitHub with /plugin-manager:skill or $skill, see ../a/b.md and ensure.py."
        self.assertEqual(["GitHub"], NAMES.findall(sample))
        self.assertTrue(CALL_FORM.search(sample))
        self.assertTrue(PATH.findall(sample))
        self.assertEqual(
            {"make"}, {w for s in CODE.findall(sample) for w in re.findall(r"\w+", s)} & TOOLS
        )
        self.assertEqual([], NAMES.findall("Every message and all messages stay free words."))


class SkillsReferToTheStandardTests(unittest.TestCase):
    def test_the_five_skills_of_the_manager_refer_to_the_standard_under_read_first(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(TOKEN, text)
                self.assertTrue(refers_to_standard(text))

    def test_the_reference_resolves_from_the_skill_folder(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertTrue((ROOT / "skills" / name / TOKEN).is_file())


if __name__ == "__main__":
    unittest.main()

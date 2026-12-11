"""R37: an emptied section of a hand-written page is named with what belongs there."""

import unittest
from pathlib import Path

from messages import base as messages
from verify import docs

ROOT = Path(__file__).resolve().parents[3]

TEXTS = messages.Texts.of(ROOT / "skills")
NAVIGATION = '**English** | [Deutsch](README.de.md)\n\n<img src="assets/icon.png" alt="Demo">\n\n[Start](README.md) · [Skills](.plugins/plugin-manager/docs/en/skills.md)'


def found(name, text, kind="plugin"):
    return docs.open_sections(name, text, "en", kind, TEXTS, "en")


def headings(warnings):
    return [warning.split('"')[1] for warning in warnings]


class EmptiedSections(unittest.TestCase):
    def test_every_emptied_section_of_a_skill_page_is_named_with_its_hint(self):
        page = "# :count\n\n## Description\n\n## Workflow\n\n<!-- later -->\n\n## Example\n\n### A call\n\n## Reads and writes\n\n---\n"
        warnings = found(".plugins/plugin-manager/docs/en/skills/count.md", page)
        labels = list(docs.SECTION_LABELS["en"])
        self.assertEqual(labels, headings(warnings))
        self.assertTrue(
            all(warning.count(": ") >= 2 for warning in warnings), warnings
        )  # each carries what belongs there

    def test_text_a_code_block_or_a_sub_section_fills_a_section(self):
        labels = list(docs.SECTION_LABELS["en"])
        page = (
            "# :count\n\n## {}\n\nCounts.\n\n## {}\n\n```bash\n## a comment\ncount\n```\n\n"
            "## {}\n\n### A call\n\nCount these.\n\n## {}\n\n[Files](../files.md)\n"
        ).format(*tuple(labels))
        self.assertEqual(
            [], found(".plugins/plugin-manager/docs/en/skills/count.md", page)
        )

    def test_the_introduction_and_the_quick_start_of_a_start_page(self):
        page = "# Demo\n\n" + NAVIGATION + "\n\n## ⚡ Quick start\n\n## 🛠 Features\n"
        self.assertEqual(
            ["introduction", "⚡ Quick start"], headings(found("README.md", page))
        )
        filled = page.replace("## ⚡", "Counts fictional things.\n\n## ⚡").replace(
            "## 🛠", "Install it.\n\n## 🛠"
        )
        self.assertEqual([], found("README.md", filled))

    def test_the_start_page_of_a_marketplace_and_its_entries(self):
        page = (
            "# Market\n\n"
            + NAVIGATION
            + "\n\n## 📦 Plugins\n\n### Demo\n\n[README](https://github.com/example/demo)\n"
        )
        self.assertEqual(
            ["introduction", "Demo"], headings(found("README.md", page, "marketplace"))
        )
        self.assertEqual(
            ["introduction"],
            headings(found("README.md", "# Market\n\n## 📦 Plugins\n", "marketplace")),
        )  # no plugin listed


if __name__ == "__main__":
    unittest.main()

"""R34: writing the generated pages: refreshed, headings required by verify, a page of the person never replaced."""

import json
import tempfile
import unittest
from pathlib import Path

from messages import base as messages
from verify import docs

from tests.support.delivery import documentation

ROOT = Path(__file__).resolve().parents[3]


TEXTS = messages.Texts.of(ROOT / "skills")


class GeneratedPageWrites(unittest.TestCase):
    def test_a_generated_page_is_refreshed_and_a_changed_heading_is_a_finding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / ".plugins/plugin-manager/docs").mkdir(parents=True)
            (root / ".plugins/plugin-manager/docs/documentation.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "documentation": {
                            "languages": ["de"],
                            "default_language": "de",
                        },
                    }
                )
            )
            self.assertEqual(
                [
                    ".plugins/plugin-manager/docs/de/installation.md",
                    ".plugins/plugin-manager/docs/de/skills.md",
                    ".plugins/plugin-manager/docs/de/concepts.md",
                ],
                documentation.write_generated_pages(root),
            )
            self.assertEqual([], documentation.write_generated_pages(root))
            page = root / ".plugins/plugin-manager/docs/de/concepts.md"
            heading = ".plugins/plugin-manager/docs/de/concepts.md: the headings"
            self.assertFalse(
                [e for e in docs.validate(root, texts=TEXTS) if e.startswith(heading)]
            )
            page.write_text(
                page.read_text().replace("### Ein Beispiel", "### Eigenes", 1)
            )
            self.assertTrue(
                [e for e in docs.validate(root, texts=TEXTS) if e.startswith(heading)]
            )
            self.assertEqual(
                [".plugins/plugin-manager/docs/de/concepts.md"],
                documentation.write_generated_pages(root),
            )

    def test_a_page_of_the_person_at_a_generated_path_is_never_replaced_and_nothing_is_written(
        self,
    ):  # R34
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / ".plugins/plugin-manager/docs/de").mkdir(parents=True)
            (root / ".plugins/plugin-manager/docs/documentation.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "documentation": {
                            "languages": ["de"],
                            "default_language": "de",
                        },
                    }
                )
            )
            (root / ".plugins/plugin-manager/docs/de/concepts.md").write_text(
                "# Own development notes\n\nWritten by hand.\n"
            )
            before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with self.assertRaises(ValueError) as caught:
                documentation.write_generated_pages(root)
            self.assertEqual("page_not_generated", caught.exception.code)
            self.assertEqual(
                before, {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            )

    def test_docs_asks_before_it_deletes_files_it_did_not_create(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "plugin.json").write_text(json.dumps({"name": "demo"}))
            (root / "skills/one").mkdir(parents=True)
            (root / "skills/one/SKILL.md").write_text(
                "---\nname: one\ndescription: One.\n---\n"
            )
            pages = root / ".plugins/plugin-manager/docs/de"
            pages.mkdir(parents=True)
            own = ("concepts.md", "installation.md")
            for name in own:
                (pages / name).write_text("# Own notes\n")
            (pages / "other.md").write_text("# Stays\n")
            before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            asked = documentation.run(
                root, root, languages=["de"], message_language="de"
            )
            self.assertEqual(
                [
                    ".plugins/plugin-manager/docs/de/" + n
                    for n in sorted(own, reverse=True)
                ],
                asked["foreign_pages"],
            )
            self.assertIn("nicht von mir erstellt", asked["question"])
            self.assertEqual(
                ["Ja, löschen und neu erstellen", "Nein"], asked["choices"]
            )
            self.assertIn("nicht erstellt", asked["declined_message"])
            self.assertNotIn(
                ":verify", asked["declined_message"]
            )  # nothing for it to check yet
            self.assertEqual(
                before, {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            )
            done = documentation.run(
                root,
                root,
                languages=["de"],
                message_language="de",
                replace_foreign=True,
            )
            self.assertIn("result_message", done)
            self.assertNotIn("Own notes", (pages / "concepts.md").read_text())
            self.assertEqual("# Stays\n", (pages / "other.md").read_text())
            self.assertFalse(
                [w for w in done["warnings"] if "nicht von :docs erstellt" in w]
            )
            (pages / "concepts.md").write_text("# Own notes\n")
            found = docs.validate(root, "de", texts=TEXTS)
            self.assertTrue(
                [w for w in found if "nicht von :docs erstellt" in w], found
            )
            again = documentation.run(root, root, message_language="de")
            self.assertIn(":verify", again["declined_message"])


if __name__ == "__main__":
    unittest.main()

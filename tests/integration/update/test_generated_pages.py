"""R34: writing the generated pages: refreshed, headings required by verify, a page of the person never replaced."""

import json
import tempfile
import unittest
from pathlib import Path

import messages_base
from verify import docs

from tests.support.delivery import documentation

ROOT = Path(__file__).resolve().parents[3]


TEXTS = messages_base.Texts(ROOT / "skills/_shared/messages")


class GeneratedPageWrites(unittest.TestCase):
    def test_a_generated_page_is_refreshed_and_a_changed_heading_is_a_finding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / ".plugins/plugin-manager/docs").mkdir(parents=True)
            (root / ".plugins/plugin-manager/docs/documentation.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "documentation": {"languages": ["de"], "default_language": "de"},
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
            self.assertFalse([e for e in docs.validate(root, texts=TEXTS) if e.startswith(heading)])
            page.write_text(page.read_text().replace("### Ein Beispiel", "### Eigenes", 1))
            self.assertTrue([e for e in docs.validate(root, texts=TEXTS) if e.startswith(heading)])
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
                        "documentation": {"languages": ["de"], "default_language": "de"},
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


if __name__ == "__main__":
    unittest.main()

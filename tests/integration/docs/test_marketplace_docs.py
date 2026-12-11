"""R54: the documentation of a marketplace (fictional data)."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support.delivery import documentation

ROOT = Path(__file__).resolve().parents[3]


class MarketplaceDocs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "fictional-market",
                    "displayName": "Fictional",
                    "plugins": [
                        {
                            "name": "demo",
                            "displayName": "Demo Plugin",
                            "description": "Does fictional things.",
                            "repository": "https://github.com/example/demo.git",
                        }
                    ],
                }
            )
        )
        (self.root / "assets").mkdir()
        (self.root / "assets/icon.png").write_bytes(b"x")
        (self.root / ".plugins/plugin-manager/docs").mkdir(parents=True)
        (self.root / ".plugins/plugin-manager/docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {
                        "languages": ["de", "en"],
                        "default_language": "de",
                    },
                    "marketplace_url": "https://github.com/example/market",
                }
            )
        )
        self.result = documentation.run(self.root, self.root)

    def pages(self):
        return sorted(
            p.relative_to(self.root).as_posix() for p in self.root.rglob("*.md")
        )

    def test_the_pages_of_a_marketplace_and_nothing_per_plugin(self):
        expected = ["README.en.md", "README.md"] + [
            f".plugins/plugin-manager/docs/{lang}/{n}.md"
            for lang in ("de", "en")
            for n in ("concepts", "installation")
        ]
        self.assertEqual(sorted(expected), self.pages())
        readme = (self.root / "README.md").read_text()
        self.assertIn(
            "## 📦 Plugins\n\n### Demo Plugin\n\nDoes fictional things.\n\n📖 [Demo Plugin – Mehr dazu](https://github.com/example/demo#readme)",
            readme,
        )
        install = (
            self.root / ".plugins/plugin-manager/docs/de/installation.md"
        ).read_text()
        self.assertIn("Das installiert noch kein Plugin", install)
        self.assertNotIn("plugin install", install)
        english = (
            self.root / ".plugins/plugin-manager/docs/en/installation.md"
        ).read_text()  # R54: the English page says it too
        self.assertIn("That installs no plugin yet", english)
        self.assertNotIn("plugin install", english)
        self.assertNotIn("codex plugin add", english)

    def test_every_generated_page_ends_with_the_footer_that_names_docs_in_both_call_forms(
        self,
    ):  # R34, R54
        for name in (
            n for n in self.pages() if n.startswith(".plugins/plugin-manager/docs/")
        ):
            with self.subTest(page=name):
                last = (
                    (self.root / name)
                    .read_text(encoding="utf-8")
                    .rstrip()
                    .split("\n")[-1]
                )
                self.assertIn(
                    "`/plugin-manager:docs` (in Codex: `$plugin-manager:docs`)", last
                )

    def test_every_page_has_a_navigation_line_with_exactly_start_installation_and_concepts(
        self,
    ):  # R54
        expected = {
            "README.md": "[Start](README.md) · [Installation](.plugins/plugin-manager/docs/de/installation.md) · [Begriffe](.plugins/plugin-manager/docs/de/concepts.md)",
            "README.en.md": "[Home](README.en.md) · [Installation](.plugins/plugin-manager/docs/en/installation.md) · [Concepts](.plugins/plugin-manager/docs/en/concepts.md)",
        }
        for language, start, names in (
            ("de", "[Start](../../../../README.md)", ("Installation", "Begriffe")),
            ("en", "[Home](../../../../README.en.md)", ("Installation", "Concepts")),
        ):
            line = " · ".join(
                [start]
                + [
                    "[{}]({}.md)".format(*pair)
                    for pair in zip(names, ("installation", "concepts"))
                ]
            )
            for page in ("installation", "concepts"):
                expected[f".plugins/plugin-manager/docs/{language}/{page}.md"] = line
        self.assertEqual(sorted(expected), self.pages())
        for name, line in expected.items():
            with self.subTest(page=name):
                navigation = [
                    row
                    for row in (self.root / name).read_text().splitlines()
                    if row.startswith(("[Home]", "[Start]"))
                ]
                self.assertEqual([line], navigation)

    def test_only_the_introduction_is_open_and_a_former_page_or_missing_entry_is_a_warning(
        self,
    ):
        self.assertEqual(
            {"README.md", "README.en.md"},
            {w.split(":")[0] for w in documentation.validate(self.root)},
        )
        (self.root / ".plugins/plugin-manager/docs/de/plugins.md").write_text("# old")
        readme = self.root / "README.md"
        readme.write_text(readme.read_text().replace("### Demo Plugin", "### Anderes"))
        found = " ".join(documentation.validate(self.root))
        self.assertIn(
            ".plugins/plugin-manager/docs/de/plugins.md: page of the former structure",
            found,
        )
        self.assertIn("lacks the entry ### Demo Plugin", found)

    def test_every_page_of_the_former_structure_is_a_warning_and_is_never_converted(
        self,
    ):  # R37, R54
        for language in ("de", "en"):
            for former in (
                "README.md",
                "usage.md",
                "screens.md",
                "faq.md",
                "storage.md",
                "plugins.md",
                "files.md",
                "skills.md",
            ):
                (
                    self.root / ".plugins/plugin-manager/docs" / language / former
                ).write_text("# old")
        found = documentation.validate(self.root, "en")
        for language in ("de", "en"):
            for former in (
                "README.md",
                "usage.md",
                "screens.md",
                "faq.md",
                "storage.md",
                "plugins.md",
                "files.md",
                "skills.md",
            ):
                with self.subTest(
                    page=f".plugins/plugin-manager/docs/{language}/{former}"
                ):
                    self.assertIn(
                        f".plugins/plugin-manager/docs/{language}/{former}: page of the former structure; remove it (nothing is converted)",
                        found,
                    )
                    self.assertEqual(
                        "# old",
                        (
                            self.root
                            / ".plugins/plugin-manager/docs"
                            / language
                            / former
                        ).read_text(),
                    )

    def start_pages_anew(self):
        """The start pages as docs writes them from the current marketplace.json."""
        for name in ("README.md", "README.en.md"):
            (self.root / name).unlink(missing_ok=True)
        documentation.scaffold(self.root, self.root, languages=["de", "en"])

    def test_a_new_marketplace_receives_a_start_page_in_the_expected_structure(self):
        self.start_pages_anew()
        self.assertEqual(
            [],
            [
                w
                for w in documentation.validate(self.root)
                if w.startswith("README")
                and "lacks the entry" not in w
                and "is still to be written" not in w
            ],
        )

    def test_the_link_to_a_readme_comes_from_the_repository_field_alone_and_a_missing_one_is_a_coded_failure(
        self,
    ):  # R54, R37
        entry = {"name": "demo", "repository": "https://github.com/example/demo.git"}
        self.assertEqual(
            "https://github.com/example/demo",
            documentation.readme_link(entry, "marketplace.json"),
        )
        for other in (
            {"name": "demo", "homepage": "https://example.test/demo"},
            {"name": "demo", "source": {"url": "https://github.com/example/demo.git"}},
            {"name": "demo", "repository": " "},
            {"name": "demo", "repository": 5},
        ):  # no fallback to another field
            with self.assertRaises(ValueError) as caught:
                documentation.readme_link(other, "marketplace.json")
            self.assertEqual(
                ("PLUGIN_README_LINK_MISSING", "demo", "marketplace.json"),
                (
                    caught.exception.code,
                    caught.exception.facts["name"],
                    caught.exception.facts["path"],
                ),
            )

    def test_creating_and_checking_use_the_same_link_and_a_missing_repository_stops_both(
        self,
    ):  # R54, R37
        self.start_pages_anew()
        self.assertEqual(
            [],
            [
                w
                for w in documentation.validate(self.root)
                if "needs a link" in w or "lacks the entry" in w
            ],
        )
        self.assertEqual(
            "https://github.com/example/demo",
            documentation.plugins_info(self.root)[0][2],
        )
        data = json.loads((self.root / "marketplace.json").read_text())
        data["plugins"][0].pop("repository")
        data["plugins"][0]["homepage"] = "https://github.com/example/demo"
        (self.root / "marketplace.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError) as caught:
            documentation.plugins_info(self.root)
        self.assertEqual("PLUGIN_README_LINK_MISSING", caught.exception.code)
        shutil.copytree(
            ROOT / "skills/_shared/messages", self.root / "skills/_shared/messages"
        )  # the check words its findings from the texts of the checked repository
        for language, marker, other in (
            ("en", "no repository address", "keine Repository-Adresse"),
            ("de", "keine Repository-Adresse", "no repository address"),
        ):
            found = " ".join(documentation.validate(self.root, language))
            self.assertIn(marker, found)
            self.assertNotIn(
                other, found
            )  # the language of the call, not of the page the finding stands on
            self.assertNotIn("PLUGIN_README_LINK_MISSING", found)

    def test_an_empty_plugin_entry_names_what_belongs_there_and_no_quick_start(
        self,
    ):  # R37, R54
        data = json.loads((self.root / "marketplace.json").read_text())
        data["plugins"][0]["description"] = ""
        (self.root / "marketplace.json").write_text(json.dumps(data))
        self.start_pages_anew()
        found = [
            w
            for w in documentation.validate(self.root)
            if '"Demo Plugin" is still to be written' in w
        ]
        self.assertEqual(2, len(found), found)
        for warning in found:
            self.assertIn("a link to its README", warning)
            self.assertNotIn("install", warning)


if __name__ == "__main__":
    unittest.main()

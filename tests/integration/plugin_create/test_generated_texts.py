"""Texts the Manager writes into files come from its message files and templates (R6, R14, R30, R53, R54).
Expectations are literals; the other texts used to show the source are fictional."""

import json
import tempfile
import unittest
from pathlib import Path

from messages_base import Texts

from tests.support.delivery import (
    CTX,
    documentation,
    licensing,
    make_context,
    workflows,
)

ROOT = Path(__file__).resolve().parents[3]


REAL_TEXTS = CTX.texts

FICTIONAL = {
    "marketplace_summary": "FICTIONAL SUMMARY",
    "not_implemented": "FICTIONAL PENDING",
    "more": "FICTIONAL MORE",
    "not_set": "FICTIONAL OPEN",
    "wanted_plugin": "FICTIONAL PLUGIN",
}


class GeneratedTexts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()

    def fictional_texts(self):
        (self.folder / "plugin").mkdir()
        (self.folder / "plugin/en.json").write_text(
            json.dumps({"files": FICTIONAL}), encoding="utf-8"
        )
        return Texts(self.folder)

    def test_the_inserted_sentences_and_words(self):
        expected = {
            "de": (
                "Dieser Marketplace listet Plugins für Claude und Codex. Füge ihn einmal hinzu und installiere daraus, was du "
                "brauchst; wie, steht unter [Installation](docs/de/installation.md).",
                "Noch nicht implementiert.",
                "Mehr dazu",
                "(noch nicht festgelegt)",
                "das gewünschte Plugin",
            ),
            "en": (
                "This marketplace lists plugins for Claude and Codex. Add it once and install what you need from it; "
                "[Installation](docs/en/installation.md) shows how.",
                "Not implemented yet.",
                "More",
                "(not set yet)",
                "the plugin you want",
            ),
        }
        keys = ("marketplace_summary", "not_implemented", "more", "not_set", "wanted_plugin")
        for language, words in expected.items():
            with self.subTest(language=language):
                self.assertEqual(dict(zip(keys, words)), REAL_TEXTS.section("files", language))

    def test_the_code_inserts_the_words_of_the_given_texts(self):
        given = make_context(texts=self.fictional_texts())
        page = workflows.marketplace_start_page("en", "README.en.md", "Fictional", [], ctx=given)
        self.assertIn("FICTIONAL SUMMARY", page)
        listed = documentation.fill_listings(
            "{{SKILL_FEATURES}}", "en", skills=[("one", "")], section_text="x", ctx=given
        )
        self.assertIn("[:one – FICTIONAL MORE](docs/en/skills/one.md)", listed)
        facts = {"id": "<plugin>@fictional"}
        self.assertEqual(
            "FICTIONAL PLUGIN",
            documentation.fill_installation("{{PLUGIN_LABEL}}", facts, "en", ctx=given),
        )

    def test_the_license_record_is_the_template_of_the_decision(self):
        (self.folder / "docs").mkdir()
        licensing.document(self.folder, {"identifier": "MIT", "file": "LICENSE"})
        self.assertEqual(
            "# License / Lizenz\n\nMIT: [License text / Lizenztext](../LICENSE).\n\n"
            "The selected license file is present. / Die gewählte Lizenzdatei ist vorhanden.\n",
            (self.folder / "docs/license.md").read_text(encoding="utf-8"),
        )
        licensing.document(self.folder, {"identifier": None, "file": None})
        self.assertEqual(
            "# License / Lizenz\n\nThe licensing decision was explicitly deferred; no license is granted by this "
            "scaffold. / Die Lizenzentscheidung wurde ausdrücklich vertagt; dieses Gerüst erteilt keine Lizenz.\n",
            (self.folder / "docs/license.md").read_text(encoding="utf-8"),
        )

    def test_the_license_check_compares_with_the_given_template(self):
        (self.folder / "docs").mkdir()
        (self.folder / ".claude-plugin").mkdir()
        for name in ("plugin.json", ".claude-plugin/plugin.json"):
            (self.folder / name).write_text("{}")
        licenses = self.folder / "data/templates/licenses"
        licenses.mkdir(parents=True)
        (licenses / "record-deferred.md").write_text("# Fictional\n\nFictional deferral.\n")
        given = make_context(data=self.folder / "data")
        decision = {"status": "deferred", "identifier": None, "file": None, "content": None}
        licensing.document(self.folder, decision, ctx=given)
        self.assertTrue(licensing.check(self.folder, decision, ctx=given)["valid"])
        self.assertEqual(
            ["Persistent licensing decision differs"],
            licensing.check(self.folder, decision)["errors"],
        )
        self.assertEqual(
            ["Die festgehaltene Lizenzentscheidung weicht ab"],
            licensing.check(self.folder, decision, "de")["errors"],
        )

    def test_the_skeleton_entry_and_default_description(self):
        entry = (ROOT / "skills/_shared/templates/skeleton-skill/entry.md").read_text(
            encoding="utf-8"
        )
        self.assertTrue(
            entry.startswith(
                "---\nname: {{SKILL_NAME}}\ndescription: Unimplemented plugin skeleton; no domain "
                "behavior is available.\n---\n"
            )
        )
        self.assertIn("`../_shared/references/operator-language.md`", entry)
        self.assertEqual(
            "Unimplemented plugin skeleton; domain requirements are pending.",
            REAL_TEXTS.section("generator", "en")["skeleton_description"],
        )
        self.assertEqual(
            "Nicht umgesetztes Plugin-Gerüst; die fachlichen Anforderungen stehen noch aus.",
            REAL_TEXTS.section("generator", "de")["skeleton_description"],
        )


if __name__ == "__main__":
    unittest.main()

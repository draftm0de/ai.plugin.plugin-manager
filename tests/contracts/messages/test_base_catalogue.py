"""R30: the texts that come with the modules, and the wording of the commands of a fix."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / "skills/_shared"
MESSAGES = ROOT / "skills/_plugins/plugin-manager/messages"
ENSURE_TEXTS = ROOT / "skills/_plugins/plugin-manager/ensure/texts"
FORBIDDEN = re.compile(
    r"\b(exit|json|stderr|traceback|schema|evidence|hash|lock|manifest|migration|generator)\b|\b(Ihr|Ihre|Ihren|Ihrer|Ihnen)\b",
    re.IGNORECASE,
)


def load(name):
    spec = importlib.util.spec_from_file_location(
        "catalogue_" + name, MESSAGES / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BaseCatalogueTests(unittest.TestCase):
    def setUp(self):
        self.base = load("base")

    def test_every_entry_that_comes_with_a_module_has_the_layout_in_both_languages_without_technical_words(
        self,
    ):
        texts = self.base.Texts(
            MESSAGES / "texts", None, (ENSURE_TEXTS,)
        )  # without this plugin's own wording
        for code in texts.failures("en"):
            for language, headline, please, again in (
                (
                    "en",
                    "could not be completed, because",
                    "Please",
                    "Then call /demo:count (in Codex: $demo:count) again.",
                ),
                (
                    "de",
                    "konnte nicht abgeschlossen werden, weil",
                    "Bitte",
                    "Rufe danach /demo:count (in Codex: $demo:count) erneut auf.",
                ),
            ):
                text = self.base.render_failure(
                    texts,
                    code,
                    language,
                    "demo",
                    "count",
                    path="/p",
                    commit="abc123",
                    findings="1.1",
                    key="k",
                    name="n",
                    files="a, b",
                    target="claude",
                    command="claude plugin install",
                    pointer="docs/x.md",
                    entry="e",
                    entry_display="E",
                    display="D",
                    file="f",
                    link="l",
                    skill_name="s",
                    title="t",
                    limit="200",
                    length="201",
                    section="S",
                    named="N",
                    line="L",
                    places="p:1",
                    codes="A, B",
                    failure_code="C",
                    cli="claude",
                    version="9.9.9",
                    folder="F",
                    address="a",
                )
                parts = text.split("\n\n")
                if code in texts.neutral(
                    "commands", {}
                ):  # request with colon, code block, remaining sentences
                    self.assertEqual(4, len(parts), code)
                    self.assertTrue(parts[1].endswith(":"), code)
                    first, second = parts[0], parts[1] + " " + parts[3]
                else:
                    first, second = parts
                self.assertIn(headline, first, code)
                self.assertTrue(second.startswith(please), code)
                self.assertTrue(second.endswith(again), code)
                self.assertNotIn("{", text, code)
                self.assertIsNone(FORBIDDEN.search(text), (code, language, text))

    def test_the_sync_commands_of_the_managed_codes_stand_in_the_code_block_in_both_languages(
        self,
    ):  # R30
        texts = self.base.Texts.of(SHARED.parent)
        expected = {
            ("METADATA_STALE", "en"): [
                "The count action could not be completed, because the committed host files are missing or out of date (a, b). Nothing was changed.",
                "Please generate them again by running this command in a terminal in the repository folder:",
                "```bash\nmake sync\n```",
                "Then run the command again. Then call /demo:count (in Codex: $demo:count) again.",
            ],
            ("METADATA_STALE", "de"): [
                "Die Aktion count konnte nicht abgeschlossen werden, weil die eingecheckten Host-Dateien fehlen oder veraltet sind (a, b). Es wurde nichts ge\u00e4ndert.",
                "Bitte erzeuge sie neu, indem du in einem Terminal im Repository-Ordner diesen Befehl ausf\u00fchrst:",
                "```bash\nmake sync\n```",
                "F\u00fchre danach den Befehl erneut aus. Rufe danach /demo:count (in Codex: $demo:count) erneut auf.",
            ],
            ("CATALOG_STALE", "en"): [
                "The count action could not be completed, because the catalogs of the marketplace are missing or out of date (a, b). Nothing was changed.",
                "Please generate them again by running this command in a terminal in the repository folder:",
                "```bash\nmake sync\n```",
                "Then run the command again. Then call /demo:count (in Codex: $demo:count) again.",
            ],
            ("CATALOG_STALE", "de"): [
                "Die Aktion count konnte nicht abgeschlossen werden, weil die Kataloge des Marketplace fehlen oder veraltet sind (a, b). Es wurde nichts ge\u00e4ndert.",
                "Bitte erzeuge sie neu, indem du in einem Terminal im Repository-Ordner diesen Befehl ausf\u00fchrst:",
                "```bash\nmake sync\n```",
                "F\u00fchre danach den Befehl erneut aus. Rufe danach /demo:count (in Codex: $demo:count) erneut auf.",
            ],
        }
        for (code, language), parts in expected.items():
            with self.subTest(code=code, language=language):
                self.assertEqual(
                    "\n\n".join(parts),
                    self.base.render_failure(
                        texts, code, language, "demo", "count", files="a, b"
                    ),
                )

    def test_every_failure_code_of_the_language_helper_is_worded_in_the_texts(self):
        codes = set(
            re.findall(
                r"OperatorLanguageError\([\"']([A-Z_]+)[\"']",
                (SHARED / "scripts/operator_language.py").read_text(),
            )
        )
        self.assertTrue(codes)
        for language in ("de", "en"):
            self.assertLessEqual(
                codes, set(self.base.Texts.of(SHARED.parent).failures(language))
            )


if __name__ == "__main__":
    unittest.main()

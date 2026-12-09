"""R26, R30: the shipped message catalogue of the Manager: layout, wording and the same codes in both languages."""

import json
import re
import unittest
from pathlib import Path

from tests.support import project_setup_fixture as fx

ROOT = Path(__file__).resolve().parents[3]
FORBIDDEN = re.compile(
    r"\b(exit|json|stderr|traceback|schema|evidence|hash|lock|manifest|migration|generator|transaction|checksums?)\b|\bPrüfsumm\w*|"
    r"\b(Öffnen|Führen|Rufen|Prüfen|Starten|Wählen|Verwenden|Geben|Nutzen|Legen|Setzen) Sie\b|\b(Ihr|Ihre|Ihrem|Ihren|Ihrer|Ihnen)\b",
    re.I,
)
FACTS = {
    "path": "/Users/demo/plugin.a",
    "root": "/Users/demo",
    "address": "https://x.test/a.git",
    "origin": "https://github.com/o/n.git",
    "repo": "plugin.a",
    "key": "io.example.distribution",
    "reason": "a shared file needs your decision",
    "name": "demo-market",
    "finding": "1.1",
    "commit": "abc123def456",
    "findings": "1.1, 2.3",
    "files": "a.md, b.md",
    "target": "claude",
    "command": "claude plugin install",
    "pointer": "docs/x.md",
    "entry": "e",
    "entry_display": "E",
    "display": "D",
    "file": "f",
    "link": "l",
    "skill_name": "s",
    "title": "t",
    "limit": "200",
    "length": "201",
    "section": "S",
    "named": "N",
    "line": "L",
    "places": "p:1",
    "codes": "A, B",
    "failure_code": "C",
    "folder": "F",
    "areas": "A, B",
    "cli": "claude",
    "version": "9.9.9",
}


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.messages = fx.load_state().messages
        import messages_base

        self.base = messages_base
        self.texts = fx.load_state().shared.texts

    def test_every_catalogue_entry_has_the_layout_in_both_languages_and_no_technical_words(self):
        for code in self.texts.failures("en"):
            for lang, headline, please in (
                ("en", "could not be completed, because", "Please"),
                ("de", "konnte nicht abgeschlossen werden, weil", "Bitte"),
            ):
                text = self.messages.render("setup", code, FACTS, lang, changed="language")
                parts = text.split("\n\n")
                commands = self.texts.neutral("commands", {})
                if commands.get(code):  # request with colon, code block, remaining sentences
                    first, request, block, rest = parts[0], parts[1], parts[2], parts[3]
                    self.assertTrue(request.endswith(":"), code)
                    self.assertEqual(
                        ["```bash", *[c.format(**FACTS) for c in commands[code]], "```"],
                        block.split("\n"),
                    )
                    second = request + " " + rest
                else:
                    first, second = parts
                self.assertIn(headline, first, code)
                self.assertTrue(second.startswith(please), code)
                self.assertTrue(
                    second.rstrip().endswith(
                        "/plugin-manager:setup (in Codex: $plugin-manager:setup) again."
                        if lang == "en"
                        else "/plugin-manager:setup (in Codex: $plugin-manager:setup) erneut auf."
                    ),
                    code,
                )
                self.assertNotIn("{", text, code)  # every fact is filled
                self.assertIsNone(FORBIDDEN.search(text), (code, lang, text))
                self.assertNotRegex(text, r"^(Why|Warum|Solution|L[öo]sung)", code)

    def test_a_fix_with_two_ways_is_worded_please_either_or_in_both_languages(
        self,
    ):  # R25: messages.md "Two ways go in one sentence"
        two_ways = (
            "address_differs",
            "license_missing",
            "repository_listed",
            "old_marketplace_missing",
            "page_not_generated",
            "folder_missing",
            "link_in_path",
            "product_exists",
            "other_content",
            "not_a_repository",
        )
        shape = {
            "en": r"^Please either .+?\bor\b.+",
            "de": r"^Bitte (\w+ )?.*?\bentweder\b.+?\boder\b.+",
        }
        for language in ("en", "de"):
            failures = self.texts.failures(language)
            for code in two_ways:
                fix = failures[code]["fix"]
                self.assertRegex(fix, shape[language], (language, code))
                self.assertEqual(
                    1, len(re.findall(r"\b(entweder|either)\b", fix)), (language, code)
                )

    def test_a_fix_that_names_the_one_real_way_says_so_in_both_languages(
        self,
    ):  # R17: no way that does not exist is offered
        for language, move in (
            ("en", "Please move the file {path} out of the folder"),
            ("de", "Bitte verschiebe die Datei {path} aus dem Ordner"),
        ):
            failures = self.texts.failures(language)
            for code in ("existing_differs",):
                self.assertTrue(failures[code]["fix"].startswith(move), (language, code))
                self.assertNotRegex(
                    failures[code]["fix"], r"\b(either|entweder|oder|or)\b", (language, code)
                )
                self.assertIn("{path}", failures[code]["cause"] + failures[code]["fix"])

    def test_a_base_fix_with_two_ways_is_worded_please_either_or_in_both_languages_of_both_kinds(
        self,
    ):  # R25, R30: messages.md "Two ways go in one sentence"
        two_ways = (
            "TEST_CASE_UNKNOWN",
            "LOCAL_SOURCES_INVALID",
            "LOCAL_CHECKOUT_MISSING",
            "LOCAL_CLI_MISSING",
            "TEST_CLI_MISSING",
            "KIND_NOT_PLUGIN",
            "KIND_NOT_MARKETPLACE",
            "DOCS_LANGUAGES_UNSET",
            "DOCS_LANGUAGES_CONFLICT",
            "FAILURE_RAISED_FREE",
            "DISTRIBUTION_SOURCE_MISSING",
            "PAYLOAD_ASSET_MISSING",
            "SYNC_FILE_SPECIAL",
        )
        shape = {
            "en": r"^Please either .+?\bor\b.+",
            "de": r"^Bitte (\w+ )?.*?\bentweder\b.+?\boder\b.+",
        }
        checked = 0
        for kind in ("plugin", "marketplace"):
            for language in ("en", "de"):
                path = (
                    ROOT
                    / "skills/_shared/templates"
                    / kind
                    / "sync/skills/_shared/messages/base"
                    / (language + ".json")
                )
                failures = json.loads(path.read_text(encoding="utf-8"))["failures"]
                for code in two_ways:
                    if code in failures:
                        checked += 1
                        fix = failures[code]["fix"]
                        self.assertRegex(fix, shape[language], (kind, language, code))
                        self.assertEqual(
                            1,
                            len(re.findall(r"\b(entweder|either)\b", fix)),
                            (kind, language, code),
                        )
        self.assertEqual(46, checked)

    def test_no_text_a_person_reads_names_a_transaction(
        self,
    ):  # R25: every message file, not only the failure catalogue
        def strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, dict):
                for item in value.values():
                    yield from strings(item)
            elif isinstance(value, list):
                for item in value:
                    yield from strings(item)

        files = sorted((ROOT / "skills/_shared/messages").glob("*/*.json"))
        self.assertTrue(files)
        for path in files:
            if path.name == "neutral.json":
                continue  # shell commands, no wording
            for text in strings(json.loads(path.read_text(encoding="utf-8"))):
                self.assertIsNone(
                    re.search(r"\btransaktion|\btransaction", text, re.I), (str(path), text)
                )

    def test_every_code_of_the_state_helper_has_its_wording_and_names_the_entry_in_full(
        self,
    ):  # R26
        def said(code, language="en", changed="none", **facts):
            return self.messages.render("setup", code, facts, language, changed)

        for code in (
            "no_decision",
            "stale_decision",
            "template_base",
            "other_content",
            "unsupported_format",
            "not_configured",
            "link_in_path",
            "wrong_type",
            "unreadable",
            "folder_missing",
            "manager_target",
            "identity_differs",
            "already_configured",
            "not_associated",
            "language_differs",
            "language_not_saved",
            "changed_meanwhile",
            "content_differs",
            "ARGS_INVALID",
        ):
            self.assertIn(code, self.texts.failures("de"), code)
        self.assertIn(
            "because /Users/demo/p/docs/a.md cannot be read. Nothing was changed.",
            said("unreadable", path="/Users/demo/p/docs/a.md"),
        )
        self.assertIn(
            "because /Users/demo/p/docs/a.md does not have the expected content after it was written. Whether anything was changed is not known.",
            said("content_differs", changed="unsure", path="/Users/demo/p/docs/a.md"),
        )
        self.assertIn(
            "because /Users/demo/p is a link or leads through one",
            said("link_in_path", path="/Users/demo/p"),
        )

    def test_the_own_texts_extend_the_base_ones_and_a_language_failure_is_a_known_cause(self):
        base = json.loads((ROOT / "skills/_shared/messages/base/en.json").read_text())["failures"]
        self.assertLessEqual(set(base), set(self.texts.failures("en")))
        text = self.messages.render(
            "setup",
            "LANGUAGE_FORMAT_UNSUPPORTED",
            {"path": "/Users/demo/p/.project/operator.json"},
            "en",
            changed="none",
        )
        self.assertIn(
            "the saved language setting /Users/demo/p/.project/operator.json has a format this version does not read. Nothing was changed.",
            text,
        )

    def test_every_code_the_scripts_raise_is_in_the_catalogue_and_the_layout_exists_once(self):
        codes = set()
        for path in (ROOT / "skills").rglob("*.py"):
            codes |= {
                found.group(2)
                for found in re.finditer(
                    r"""[Ff]ailure\(\s*(['"])([A-Za-z0-9_]+)\1""", path.read_text()
                )
            }
        self.assertTrue(codes)
        for language in ("de", "en"):
            self.assertLessEqual(codes, set(self.texts.failures(language)), language)
        for path in (ROOT / "skills").rglob("*.py"):  # no second place builds the layout
            if (
                path.name != "messages_base.py"
            ):  # only the managed module builds the layout, the Manager's catalogue included
                self.assertNotIn("could not be completed, because", path.read_text(), path)
                self.assertNotIn("was stopped, because", path.read_text(), path)

    def test_both_languages_carry_the_same_texts_with_the_same_placeholders(self):  # R30
        for part in ("base", "plugin"):
            german, english = (
                json.loads(
                    (ROOT / "skills/_shared/messages" / part / (language + ".json")).read_text(
                        encoding="utf-8"
                    )
                )
                for language in ("de", "en")
            )
            self.assertEqual(set(german), set(english), part)
            for name in set(german) - {
                "docs",
                "questions",
                "yes_no",
            }:  # compared elsewhere or different by nature
                self.assertEqual(set(german[name]), set(english[name]), (part, name))
            for code, entry in german.get("failures", {}).items():
                for key, text in entry.items():
                    self.assertEqual(
                        sorted(re.findall(r"\{[a-z_]+\}", text)),
                        sorted(re.findall(r"\{[a-z_]+\}", english["failures"][code][key])),
                        (code, key),
                    )

    def test_the_gate_message_is_deterministic_in_both_languages(self):
        self.assertEqual(
            "The docs action was stopped, because this folder is not set up yet, or only partly (a shared file needs your decision). Nothing was changed.\n\nPlease run /plugin-manager:setup (in Codex: $plugin-manager:setup) first. Then call /plugin-manager:docs (in Codex: $plugin-manager:docs) again.",
            self.messages.gate_message("docs", "sync", "en"),
        )
        self.assertEqual(
            "Die Aktion modify wurde abgebrochen, weil dieser Ordner noch nicht oder nur teilweise eingerichtet ist (eine gemeinsame Datei braucht deine Entscheidung). Es wurde nichts geändert.\n\nBitte führe zuerst /plugin-manager:setup (in Codex: $plugin-manager:setup) aus. Rufe danach /plugin-manager:modify (in Codex: $plugin-manager:modify) erneut auf.",
            self.messages.gate_message("modify", "sync", "de"),
        )


if __name__ == "__main__":
    unittest.main()

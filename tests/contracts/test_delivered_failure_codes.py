"""R26, R32: every code a delivered script raises is worded in both languages in the texts that repository receives; the language
helper reference describes the invalid call as the finished message (exit 1), not as an argparse exit code."""

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "skills/_shared/templates"
USE = re.compile(r"""(?:Failure|failure)\(\s*(['"])([A-Za-z0-9_]+)\1""")
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


def raised(kind):
    found = {}
    for path in sorted((TEMPLATES / kind / "sync/scripts").rglob("*.py")):
        for match in USE.finditer(path.read_text()):
            found.setdefault(match.group(2), path.name)
    return found


def failures(base, language):
    return json.loads((base / (language + ".json")).read_text(encoding="utf-8"))["failures"]


class DeliveredFailureCodeTests(unittest.TestCase):
    def test_every_delivered_script_raises_only_worded_codes_and_uses_some(self):
        for kind in ("plugin", "marketplace"):
            base = TEMPLATES / kind / "sync/skills/_shared/messages/base"
            codes = raised(kind)
            self.assertTrue(set(codes) >= {"FILE_AMBIGUOUS"}, kind)
            for language in ("de", "en"):
                worded = failures(base, language)
                for code, script in codes.items():
                    with self.subTest(kind=kind, language=language, code=code, script=script):
                        self.assertIn(code, worded)
                        self.assertTrue(worded[code]["cause"] and worded[code]["fix"])

    def test_the_scripts_of_both_kinds_raise_these_codes(self):
        shared = {
            "FILE_AMBIGUOUS",
            "SOURCE_NOT_REGULAR",
            "SOURCE_PATH_UNSAFE",
            "DISTRIBUTION_KEY_UNSUPPORTED",
            "FILE_FORMAT_UNSUPPORTED",
            "PLUGIN_NAME_INVALID",
            "PLUGIN_VERSION_PINNED",
            "PLUGIN_DESCRIPTION_MISSING",
            "PLUGIN_OWNS_CATALOG",
            "PLUGIN_LAYOUT_OBSOLETE",
            "PLUGIN_SKILLS_MISSING",
            "DISTRIBUTION_ENTRY_FORBIDDEN",
            "DISTRIBUTION_SOURCE_MISSING",
            "DOCS_OUTPUT_PATH_UNSAFE",
            "DOCS_POLICY_INVALID",
            "DOCS_LANGUAGES_UNSET",
            "DOCS_LANGUAGES_CONFLICT",
            "DOCS_SETTINGS_UNSUPPORTED",
            "DOCS_SETTINGS_SOURCE_SKILL",
        }
        self.assertLessEqual(shared | {"METADATA_STALE"}, set(raised("plugin")))
        self.assertLessEqual(
            shared
            | {
                "DISTRIBUTION_DESTINATION_CONFLICT",
                "PAYLOAD_LINK",
                "PAYLOAD_PRIVATE_FILE",
                "PAYLOAD_ASSET_MISSING",
                "MARKETPLACE_VERSION_PINNED",
                "MARKETPLACE_NAME_INVALID",
                "MARKETPLACE_ENTRY_EMBEDDED",
                "MARKETPLACE_ENTRY_FIELDS",
                "MARKETPLACE_ENTRY_REPOSITORY",
                "MARKETPLACE_ENTRY_NAME",
                "CATALOG_LINK",
                "CATALOG_STALE",
                "LOCAL_SOURCES_INVALID",
                "LOCAL_CHECKOUT_MISSING",
                "LOCAL_IDENTITY_MISMATCH",
                "LOCAL_REPOSITORY_MISMATCH",
                "LOCAL_OUTPUT_LINK",
                "LOCAL_OUTPUT_FOREIGN",
                "LOCAL_CLI_MISSING",
                "LOCAL_HOST_COMMAND_FAILED",
            },
            set(raised("marketplace")),
        )

    def test_every_command_of_a_fix_is_a_target_of_the_makefile_the_kind_receives(
        self,
    ):  # R30: a fix names commands that exist
        for kind in ("plugin", "marketplace"):
            sync = TEMPLATES / kind / "sync"
            targets = set(re.findall(r"(?m)^([A-Za-z0-9_-]+):", (sync / "Makefile").read_text()))
            commands = json.loads((sync / "skills/_shared/messages/base/neutral.json").read_text())[
                "commands"
            ]
            for code, lines in commands.items():
                for line in lines:
                    with self.subTest(kind=kind, code=code):
                        self.assertRegex(line, r"^make [a-z-]+$")
                        self.assertIn(line.split()[1], targets)

    def test_a_code_of_a_script_the_kind_does_not_receive_has_no_wording_in_its_texts(self):  # R30
        for kind, receives in (("plugin", True), ("marketplace", False)):
            for language in ("de", "en"):
                worded = failures(TEMPLATES / kind / "sync/skills/_shared/messages/base", language)
                self.assertEqual(receives, "SYNC_FILE_CHANGED" in worded, (kind, language))

    def test_the_text_of_an_unknown_cause_offers_a_repeat_and_a_read_only_check(
        self,
    ):  # R25, messages.md
        for kind in ("plugin", "marketplace"):
            base = TEMPLATES / kind / "sync/skills/_shared/messages/base"
            commands = json.loads((base / "neutral.json").read_text())["commands"]
            self.assertEqual(["make verify"], commands["UNKNOWN"], kind)
            for language, words in (
                ("en", ("repeat the call", "read-only check")),
                ("de", ("wiederhole", "Lese-Prüfung")),
            ):
                fix = failures(base, language)["UNKNOWN"]["fix"]
                for word in words:
                    self.assertIn(word, fix, (kind, language))

    def test_the_check_scripts_raise_these_codes_for_what_they_find(
        self,
    ):  # R26, R32: no free text is left in scripts/verify/
        structure = {
            "PLUGIN_REPOSITORY_INVALID",
            "SKILL_FRONTMATTER_MISSING",
            "LOCAL_CONFIGURATION_MISSING",
            "LOCAL_MARKETPLACE_MISSING",
            "LOCAL_CATALOG_MISMATCH",
            "LOCAL_PLUGIN_UNLISTED",
            "MARKETPLACE_DISPLAY_MISSING",
            "MARKETPLACE_ENTRY_TEXT",
            "METADATA_STALE",
            "CATALOG_STALE",
            "PLUGIN_NAME_INVALID",
            "SOURCE_PATH_UNSAFE",
            "FILE_AMBIGUOUS",
            "FILE_FORMAT_UNSUPPORTED",
            "MANAGED_FILE_MISSING",
            "MANAGED_FILE_CHANGED",
            "AGENTS_READING_MISSING",
            "STANDARD_TEXT_COPIED",
        }
        plugin_only = {
            "COMMAND_FILE_MISSING",
            "FAILURE_LAYOUT_REBUILT",
            "FAILURE_RAISED_FREE",
            "FAILURE_WORDING_MISSING",
            "MESSAGE_TEXTS_UNREADABLE",
            "MESSAGE_LAYOUT_OWN",
            "FAILURE_CODE_LANGUAGE",
            "FAILURE_CODE_PLACEHOLDERS",
            "TEST_FOLDER_UNKNOWN",
            "TEST_INIT_MISSING",
            "SYNC_LIST_MISSING",
            "SYNC_ENTRY_INVALID",
            "SYNC_REMOVED_INVALID",
            "SYNC_LISTED_AND_REMOVED",
            "SYNC_FILE_LINK",
            "SYNC_FILE_MISSING",
            "SYNC_FILE_UNLISTED",
            "SYNC_FILE_CHANGED",
            "SYNC_FILE_MODE",
            "SYNC_LIST_FORM",
        }
        self.assertLessEqual(structure | plugin_only, set(raised("plugin")))
        self.assertLessEqual(structure, set(raised("marketplace")))
        for kind in ("plugin", "marketplace"):
            base = TEMPLATES / kind / "sync/skills/_shared/messages/base"
            for language in ("de", "en"):
                self.assertLessEqual(
                    structure | (plugin_only if kind == "plugin" else set()),
                    set(failures(base, language)),
                    (kind, language),
                )

    def test_every_place_that_raises_a_code_gives_the_facts_its_wording_asks_for(
        self,
    ):  # R26: a placeholder is never left unfilled
        for kind in ("plugin", "marketplace"):
            base = TEMPLATES / kind / "sync/skills/_shared/messages/base"
            for language in ("de", "en"):
                worded = failures(base, language)
                for path in sorted((TEMPLATES / kind / "sync/scripts/verify").glob("*.py")):
                    for node in ast.walk(ast.parse(path.read_text())):
                        if not (
                            isinstance(node, ast.Call)
                            and getattr(node.func, "id", None) in ("failure", "Failure")
                            and node.args
                            and isinstance(node.args[0], ast.Constant)
                            and isinstance(node.args[0].value, str)
                        ):
                            continue
                        if any(
                            keyword.arg is None for keyword in node.keywords
                        ):  # facts handed on as they are
                            continue
                        code, given = node.args[0].value, {keyword.arg for keyword in node.keywords}
                        wanted = {
                            name[1:-1]
                            for text in worded[code].values()
                            for name in PLACEHOLDER.findall(text)
                        }
                        with self.subTest(
                            kind=kind,
                            language=language,
                            script=path.name,
                            code=code,
                            line=node.lineno,
                        ):
                            self.assertLessEqual(wanted, given | {"plugin", "skill"})

    def test_the_delivered_texts_hold_the_same_codes_with_the_same_placeholders_in_both_languages(
        self,
    ):
        for kind in ("plugin", "marketplace"):
            base = TEMPLATES / kind / "sync/skills/_shared/messages/base"
            german, english = failures(base, "de"), failures(base, "en")
            self.assertEqual(set(german), set(english), kind)
            for code, entry in english.items():
                for key, text in entry.items():
                    with self.subTest(kind=kind, code=code, key=key):
                        self.assertEqual(
                            sorted(PLACEHOLDER.findall(text)),
                            sorted(PLACEHOLDER.findall(german[code][key])),
                        )

    def test_every_delivered_entry_script_starts_through_the_command_frame_and_prints_no_raw_error(
        self,
    ):
        for relative in (
            "plugin/sync/scripts/plugin.py",
            "marketplace/sync/scripts/marketplace.py",
            "marketplace/sync/scripts/local_plugins.py",
        ):
            text = (TEMPLATES / relative).read_text()
            self.assertIn("messages_base.run(", text, relative)
            for raw in ("argparse", "'ERROR", "print("):
                self.assertNotIn(raw, text, relative)
        self.assertEqual(
            (ROOT / "scripts/plugin.py").read_bytes(),
            (TEMPLATES / "plugin/sync/scripts/plugin.py").read_bytes(),
        )

    def test_the_language_helper_reference_does_not_describe_argparse_or_exit_code_2(self):
        for path in (
            ROOT / "skills/_shared/references/operator-language-helper.md",
            TEMPLATES / "plugin/sync/skills/_shared/references/operator-language-helper.md",
        ):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("argparse", text, path)
            self.assertNotRegex(text, r"\b2 =", path)
            self.assertIn("1 = every failure", text, path)


if __name__ == "__main__":
    unittest.main()

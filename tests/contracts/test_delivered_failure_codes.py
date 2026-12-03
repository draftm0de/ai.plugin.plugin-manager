"""R26, R32: every code a delivered script raises is worded in both languages in the texts that repository receives; the language
helper reference describes the invalid call as the finished message (exit 1), not as an argparse exit code."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / 'skills/_shared/templates'
USE = re.compile(r"""(?:Failure|failure)\(\s*(['"])([A-Za-z0-9_]+)\1""")
PLACEHOLDER = re.compile(r'\{[a-z_]+\}')


def raised(kind):
    found = {}
    for path in sorted((TEMPLATES / kind / 'sync/scripts').rglob('*.py')):
        for match in USE.finditer(path.read_text()):
            found.setdefault(match.group(2), path.name)
    return found


def failures(base, language):
    return json.loads((base / (language + '.json')).read_text(encoding='utf-8'))['failures']


class DeliveredFailureCodeTests(unittest.TestCase):
    def test_every_delivered_script_raises_only_worded_codes_and_uses_some(self):
        for kind in ('plugin', 'marketplace'):
            base = TEMPLATES / kind / 'sync/skills/_shared/messages/base'
            codes = raised(kind)
            self.assertTrue(set(codes) >= {'FILE_AMBIGUOUS'}, kind)
            for language in ('de', 'en'):
                worded = failures(base, language)
                for code, script in codes.items():
                    with self.subTest(kind=kind, language=language, code=code, script=script):
                        self.assertIn(code, worded)
                        self.assertTrue(worded[code]['cause'] and worded[code]['fix'])

    def test_the_scripts_of_both_kinds_raise_these_codes(self):
        shared = {'FILE_AMBIGUOUS', 'SOURCE_NOT_REGULAR', 'SOURCE_PATH_UNSAFE', 'DISTRIBUTION_KEY_UNSUPPORTED', 'FILE_FORMAT_UNSUPPORTED',
                  'PLUGIN_NAME_INVALID', 'PLUGIN_VERSION_PINNED', 'PLUGIN_DESCRIPTION_MISSING', 'PLUGIN_OWNS_CATALOG', 'PLUGIN_LAYOUT_OBSOLETE',
                  'PLUGIN_SKILLS_MISSING', 'DISTRIBUTION_ENTRY_FORBIDDEN', 'DISTRIBUTION_SOURCE_MISSING', 'DOCS_OUTPUT_PATH_UNSAFE', 'DOCS_POLICY_INVALID',
                  'DOCS_LANGUAGES_UNSET', 'DOCS_LANGUAGES_CONFLICT', 'DOCS_SETTINGS_UNSUPPORTED', 'DOCS_SETTINGS_SOURCE_SKILL', 'DOCS_SETTINGS_POINTER'}
        self.assertLessEqual(shared | {'METADATA_STALE'}, set(raised('plugin')))
        self.assertLessEqual(shared | {'DISTRIBUTION_DESTINATION_CONFLICT', 'PAYLOAD_LINK', 'PAYLOAD_PRIVATE_FILE', 'PAYLOAD_ASSET_MISSING', 'MARKETPLACE_VERSION_PINNED', 'MARKETPLACE_NAME_INVALID', 'MARKETPLACE_ENTRY_EMBEDDED', 'MARKETPLACE_ENTRY_FIELDS',
                                       'MARKETPLACE_ENTRY_REPOSITORY', 'MARKETPLACE_ENTRY_NAME', 'CATALOG_LINK', 'CATALOG_STALE', 'LOCAL_SOURCES_INVALID',
                                       'LOCAL_CHECKOUT_MISSING', 'LOCAL_IDENTITY_MISMATCH', 'LOCAL_REPOSITORY_MISMATCH', 'LOCAL_OUTPUT_LINK',
                                       'LOCAL_OUTPUT_FOREIGN', 'LOCAL_CLI_MISSING', 'LOCAL_HOST_COMMAND_FAILED'}, set(raised('marketplace')))

    def test_the_delivered_texts_hold_the_same_codes_with_the_same_placeholders_in_both_languages(self):
        for kind in ('plugin', 'marketplace'):
            base = TEMPLATES / kind / 'sync/skills/_shared/messages/base'
            german, english = failures(base, 'de'), failures(base, 'en')
            self.assertEqual(set(german), set(english), kind)
            for code, entry in english.items():
                for key, text in entry.items():
                    with self.subTest(kind=kind, code=code, key=key):
                        self.assertEqual(sorted(PLACEHOLDER.findall(text)), sorted(PLACEHOLDER.findall(german[code][key])))

    def test_every_delivered_entry_script_starts_through_the_command_frame_and_prints_no_raw_error(self):
        for relative in ('plugin/sync/scripts/plugin.py', 'marketplace/sync/scripts/marketplace.py', 'marketplace/sync/scripts/local_plugins.py'):
            text = (TEMPLATES / relative).read_text()
            self.assertIn('messages_base.run(', text, relative)
            for raw in ('argparse', "'ERROR", 'print('):
                self.assertNotIn(raw, text, relative)
        self.assertEqual((ROOT / 'scripts/plugin.py').read_bytes(), (TEMPLATES / 'plugin/sync/scripts/plugin.py').read_bytes())

    def test_the_language_helper_reference_does_not_describe_argparse_or_exit_code_2(self):
        for path in (ROOT / 'skills/_shared/references/operator-language-helper.md',
                     TEMPLATES / 'plugin/sync/skills/_shared/references/operator-language-helper.md'):
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('argparse', text, path)
            self.assertNotRegex(text, r'\b2 =', path)
            self.assertIn('1 = every failure', text, path)


if __name__ == '__main__':
    unittest.main()

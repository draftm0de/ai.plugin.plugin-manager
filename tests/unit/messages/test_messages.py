"""R26: every failure becomes its message in Python, in one layout, in both languages, from one catalogue."""
import json
import re
import unittest
from pathlib import Path

from tests.support import project_setup_fixture as fx

ROOT = Path(__file__).resolve().parents[3]
FORBIDDEN = re.compile(r'\b(exit|json|stderr|traceback|schema|evidence|hash|lock|manifest|migration|generator)\b|'
                       r'\b(Öffnen|Führen|Rufen|Prüfen|Starten|Wählen|Verwenden|Geben|Nutzen|Legen|Setzen) Sie\b|\b(Ihr|Ihre|Ihrem|Ihren|Ihrer|Ihnen)\b', re.I)
FACTS = {'path': '/Users/demo/plugin.a', 'root': '/Users/demo', 'address': 'https://x.test/a.git', 'origin': 'https://github.com/o/n.git', 'repo': 'plugin.a', 'key': 'io.example.distribution', 'reason': 'a shared file needs your decision', 'name': 'demo-market'}


class MessagesTests(unittest.TestCase):
    def setUp(self):
        self.messages = fx.load_state().messages
        import messages_base
        self.base = messages_base
        self.texts = fx.load_state().shared.texts

    def test_every_catalogue_entry_has_the_layout_in_both_languages_and_no_technical_words(self):
        for code in self.texts.failures('en'):
            for lang, headline, please in (('en', 'could not be completed, because', 'Please'), ('de', 'konnte nicht abgeschlossen werden, weil', 'Bitte')):
                text = self.messages.render('setup', code, FACTS, lang, changed='language')
                parts = text.split('\n\n')
                commands = self.texts.neutral('commands', {})
                if code in commands:  # request with colon, code block, remaining sentences
                    first, request, block, rest = parts[0], parts[1], parts[2], parts[3]
                    self.assertTrue(request.endswith(':'), code)
                    self.assertEqual(['```bash', *[c.format(**FACTS) for c in commands[code]], '```'], block.split('\n'))
                    second = request + ' ' + rest
                else:
                    first, second = parts
                self.assertIn(headline, first, code)
                self.assertTrue(second.startswith(please), code)
                self.assertTrue(second.rstrip().endswith('/plugin-manager:setup (in Codex: $plugin-manager:setup) again.' if lang == 'en' else '/plugin-manager:setup (in Codex: $plugin-manager:setup) erneut auf.'), code)
                self.assertNotIn('{', text, code)  # every fact is filled
                self.assertIsNone(FORBIDDEN.search(text), (code, lang, text))
                self.assertNotRegex(text, r'^(Why|Warum|Solution|L[öo]sung)', code)

    def test_only_a_known_code_is_a_known_cause_everything_else_says_so_and_keeps_the_detail(self):
        known = self.messages.explain('docs', self.messages.Failure('no_origin', path='/x'), 'en')
        self.assertTrue(known['known'])
        self.assertIn('has no GitHub address yet', known['message'])
        for error in (RuntimeError('internal failure code 17'), ValueError('free text'), self.messages.Conflict if hasattr(self.messages, 'Conflict') else KeyError('k')):
            said = self.messages.explain('setup', error, 'de')
            self.assertFalse(said['known'])
            self.assertIn('weil die Ursache nicht bekannt ist', said['message'])
            self.assertNotIn('17', said['message'])
        self.assertIn('internal failure code 17', self.messages.explain('setup', RuntimeError('internal failure code 17'))['detail'])

    def test_a_state_conflict_with_a_known_code_uses_the_catalogue_with_the_folder(self):
        conflict = fx.load_state().Conflict('.', 'Folder has other content', 'not_fresh', ['a'])
        said = self.messages.explain('setup', conflict, 'de', folder='/Users/demo/p')
        self.assertTrue(said['known'])
        self.assertIn('Der Ordner /Users/demo/p bereits andere Dateien enthält'.replace('Der', 'der'), said['message'])

    def test_every_conflict_code_has_its_wording_and_names_the_entry_in_full(self):  # R26
        state = fx.load_state()
        for code, wording in self.messages.CONFLICT_CODES.items():
            self.assertIn(wording, self.texts.failures('de'), code)
        said = self.messages.explain('setup', state.Conflict('docs/a.md', 'x', 'unreadable'), 'en', changed='none', folder='/Users/demo/p')
        self.assertIn('because /Users/demo/p/docs/a.md cannot be read. Nothing was changed.', said['message'])
        after = self.messages.explain('setup', state.Conflict('docs/a.md', 'x', 'content_differs'), 'en', changed='unsure', folder='/Users/demo/p')
        self.assertIn('because /Users/demo/p/docs/a.md does not have the expected content after it was written. Whether anything was changed is not known.', after['message'])
        folder = self.messages.explain('setup', state.Conflict('.', 'x', 'link_in_path'), 'en', folder='/Users/demo/p')
        self.assertIn('because /Users/demo/p is a link or leads through one', folder['message'])

    def test_the_own_texts_extend_the_base_ones_and_a_broken_language_file_is_a_known_cause(self):
        base = json.loads((ROOT / 'skills/_shared/messages/base/en.json').read_text())['failures']
        self.assertLessEqual(set(base), set(self.texts.failures('en')))
        conflict = fx.load_state().Conflict('.project/operator.json', 'LANGUAGE_FORMAT_UNSUPPORTED', 'LANGUAGE_FORMAT_UNSUPPORTED')
        said = self.messages.explain('setup', conflict, 'en', changed='none', folder='/Users/demo/p')
        self.assertTrue(said['known'])
        self.assertIn('the saved language setting /Users/demo/p/.project/operator.json has a format this version does not read. Nothing was changed.', said['message'])
        unknown = self.messages.explain('setup', RuntimeError('x'), 'en')['message']
        self.assertIn('Whether anything was changed is not known.', unknown)

    def test_the_plugin_name_comes_from_the_context(self):  # standards/coding.md: context instead of globals
        from tests.support.bound import make_context
        context = make_context(plugin='fictional-plugin')
        for text in (self.messages.gate_message('docs', 'sync', 'en', context=context), self.messages.write_declined('en', context=context),
                     self.messages.render('setup', 'not_configured', FACTS, 'en', context=context)):
            self.assertIn('/fictional-plugin:setup', text)
            self.assertNotIn('plugin-manager', text)
        self.assertFalse(hasattr(self.messages, 'PLUGIN'))

    def test_the_language_is_the_requested_one_else_the_saved_one_else_english(self):
        import tempfile, json
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual('en', self.messages.language_for(tmp))
            self.assertEqual('de', self.messages.language_for(tmp, 'de'))
            (Path(tmp) / '.project').mkdir()
            (Path(tmp) / '.project' / 'operator.json').write_text(json.dumps({'operator_language': 'de'}))
            self.assertEqual('de', self.messages.language_for(tmp))
            self.assertEqual('en', self.messages.language_for(tmp, 'en'))
            self.assertEqual('de', self.messages.language_for(tmp, 'fr'))  # a language outside the catalogue is ignored, the saved one counts

    def test_every_code_the_scripts_raise_is_in_the_catalogue_and_the_layout_exists_once(self):
        codes = set()
        for path in (ROOT / 'skills').rglob('*.py'):
            codes |= set(re.findall(r"failure\('([a-z_]+)'", path.read_text()))
            codes |= set(re.findall(r"Failure\('([a-z_]+)'", path.read_text()))
        self.assertTrue(codes)
        for language in ('de', 'en'):
            self.assertLessEqual(codes, set(self.texts.failures(language)), language)
        for path in (ROOT / 'skills').rglob('*.py'):  # no second place builds the layout
            if path.name != 'messages_base.py':  # only the managed module builds the layout, the Manager's catalogue included
                self.assertNotIn('could not be completed, because', path.read_text(), path)
                self.assertNotIn('was stopped, because', path.read_text(), path)

    def test_both_languages_carry_the_same_texts_with_the_same_placeholders(self):  # R30
        for part in ('base', 'plugin'):
            german, english = (json.loads((ROOT / 'skills/_shared/messages' / part / (language + '.json')).read_text(encoding='utf-8')) for language in ('de', 'en'))
            self.assertEqual(set(german), set(english), part)
            for name in set(german) - {'docs', 'questions', 'yes_no'}:  # compared elsewhere or different by nature
                self.assertEqual(set(german[name]), set(english[name]), (part, name))
            for code, entry in german.get('failures', {}).items():
                for key, text in entry.items():
                    self.assertEqual(sorted(re.findall(r'\{[a-z_]+\}', text)), sorted(re.findall(r'\{[a-z_]+\}', english['failures'][code][key])), (code, key))

    def test_the_gate_message_is_deterministic_in_both_languages(self):
        self.assertEqual('The docs action was stopped, because this folder is not set up yet, or only partly (a shared file needs your decision). Nothing was changed.\n\nPlease run /plugin-manager:setup (in Codex: $plugin-manager:setup) first. Then call /plugin-manager:docs (in Codex: $plugin-manager:docs) again.',
                         self.messages.gate_message('docs', 'sync', 'en'))
        self.assertEqual('Die Aktion modify wurde abgebrochen, weil dieser Ordner noch nicht oder nur teilweise eingerichtet ist (eine gemeinsame Datei braucht deine Entscheidung). Es wurde nichts geändert.\n\nBitte führe zuerst /plugin-manager:setup (in Codex: $plugin-manager:setup) aus. Rufe danach /plugin-manager:modify (in Codex: $plugin-manager:modify) erneut auf.',
                         self.messages.gate_message('modify', 'sync', 'de'))


if __name__ == '__main__':
    unittest.main()

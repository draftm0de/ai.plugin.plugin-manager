"""R30: the managed messages_base.py builds the layout once; the managed language helper raises coded failures."""
import io
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / 'skills/_shared/templates/plugin/sync/skills/_shared'
SYNC = SHARED / 'scripts'
FORBIDDEN = re.compile(r'\b(exit|json|stderr|traceback|schema|evidence|hash|lock|manifest|migration|generator)\b|\b(Ihr|Ihre|Ihren|Ihrer|Ihnen)\b', re.I)

# the failures of the synchronized files name the command that builds the list again
SYNC_COMMANDS = {code: ['make build-skeleton-hashes'] for code in ('SYNC_LIST_MISSING', 'SYNC_ENTRY_INVALID', 'SYNC_FILE_MISSING', 'SYNC_FILE_UNLISTED', 'SYNC_FILE_CHANGED', 'SYNC_FILE_MODE', 'SYNC_LIST_FORM')}


def load(name):
    spec = importlib.util.spec_from_file_location('managed_' + name, SYNC / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SYNC))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(SYNC))
    return module


class MessagesBaseTests(unittest.TestCase):
    def setUp(self):
        self.base = load('messages_base')

    def own(self, entry, commands=None):
        """The base texts plus one fictional own failure OWN, in a temporary folder."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        folder = Path(directory.name)
        shutil.copytree(SHARED / 'messages/base', folder / 'base')
        (folder / 'plugin').mkdir()
        for language in ('de', 'en'):
            data = {'failures': {'OWN': {key: value[language] for key, value in entry.items()}}}
            (folder / 'plugin' / (language + '.json')).write_text(json.dumps(data), encoding='utf-8')
        if commands:
            (folder / 'plugin/neutral.json').write_text(json.dumps({'commands': {'OWN': commands}}))
        return folder

    def test_every_base_entry_has_the_layout_in_both_languages_without_technical_words(self):
        texts = self.base.Texts(SHARED / 'messages')
        for code in texts.failures('en'):
            for language, headline, please, again in (('en', 'could not be completed, because', 'Please', 'Then call /demo:count (in Codex: $demo:count) again.'),
                                                      ('de', 'konnte nicht abgeschlossen werden, weil', 'Bitte', 'Rufe danach /demo:count (in Codex: $demo:count) erneut auf.')):
                text = self.base.render_failure(texts, code, language, 'demo', 'count', path='/p', commit='abc123', findings='1.1', key='k', name='n', files='a, b', target='claude', command='claude plugin install', pointer='docs/x.md', entry='e', entry_display='E', display='D', file='f', link='l', skill_name='s', title='t', limit='200', length='201', section='S', named='N', line='L', places='p:1', codes='A, B', failure_code='C', cli='claude', version='9.9.9', folder='F', address='a')
                parts = text.split('\n\n')
                if code in texts.neutral('commands', {}):  # request with colon, code block, remaining sentences
                    self.assertEqual(4, len(parts), code)
                    self.assertTrue(parts[1].endswith(':'), code)
                    first, second = parts[0], parts[1] + ' ' + parts[3]
                else:
                    first, second = parts
                self.assertIn(headline, first, code)
                self.assertTrue(second.startswith(please), code)
                self.assertTrue(second.endswith(again), code)
                self.assertNotIn('{', text, code)
                self.assertIsNone(FORBIDDEN.search(text), (code, language, text))

    def test_a_code_without_a_wording_is_reported_as_not_known_and_own_texts_use_the_same_layout(self):
        text = self.base.render_failure(self.base.Texts(SHARED / 'messages'), 'NO_SUCH_CODE', 'de', 'demo', 'count')
        self.assertIn('weil die Ursache nicht bekannt ist', text)
        own = self.base.Texts(self.own({'cause': {'en': 'x {path}', 'de': 'y {path}'}, 'fix': {'en': 'Please z', 'de': 'Bitte w'}}))
        self.assertIn('because x /a.', self.base.render_failure(own, 'OWN', 'en', 'demo', 'count', path='/a'))
        self.assertEqual('en', self.base.pick_language('fr'))
        self.assertEqual('de', self.base.pick_language('de-AT'))

    def test_a_fix_made_of_commands_stands_in_one_code_block_between_request_and_repeat(self):
        own = self.base.Texts(self.own({'cause': {'en': 'x', 'de': 'y'}, 'fix': {'en': 'Please run', 'de': 'Bitte f\u00fchre aus'},
                                        'after': {'en': 'It is local.', 'de': 'Das bleibt lokal.'}}, ['git init', 'cd {path}']))
        parts = self.base.render_failure(own, 'OWN', 'en', 'demo', 'count', path='/a').split('\n\n')
        self.assertEqual(['Please run:', '```bash\ngit init\ncd /a\n```', 'It is local. Then call /demo:count (in Codex: $demo:count) again.'], parts[1:])

    def test_the_sync_commands_of_the_managed_codes_stand_in_the_code_block_in_both_languages(self):  # R30
        texts = self.base.Texts(SHARED / 'messages')
        expected = {
            ('METADATA_STALE', 'en'): ['The count action could not be completed, because the committed host files are missing or out of date (a, b). Nothing was changed.',
                                       'Please generate them again by running this command in a terminal in the repository folder:',
                                       '```bash\nmake sync\n```',
                                       'Then run the command again. Then call /demo:count (in Codex: $demo:count) again.'],
            ('METADATA_STALE', 'de'): ['Die Aktion count konnte nicht abgeschlossen werden, weil die eingecheckten Host-Dateien fehlen oder veraltet sind (a, b). Es wurde nichts ge\u00e4ndert.',
                                       'Bitte erzeuge sie neu, indem du in einem Terminal im Repository-Ordner diesen Befehl ausf\u00fchrst:',
                                       '```bash\nmake sync\n```',
                                       'F\u00fchre danach den Befehl erneut aus. Rufe danach /demo:count (in Codex: $demo:count) erneut auf.'],
            ('CATALOG_STALE', 'en'): ['The count action could not be completed, because the catalogs of the marketplace are missing or out of date (a, b). Nothing was changed.',
                                      'Please generate them again by running this command in a terminal in the repository folder:',
                                      '```bash\nmake sync\n```',
                                      'Then run the command again. Then call /demo:count (in Codex: $demo:count) again.'],
            ('CATALOG_STALE', 'de'): ['Die Aktion count konnte nicht abgeschlossen werden, weil die Kataloge des Marketplace fehlen oder veraltet sind (a, b). Es wurde nichts ge\u00e4ndert.',
                                      'Bitte erzeuge sie neu, indem du in einem Terminal im Repository-Ordner diesen Befehl ausf\u00fchrst:',
                                      '```bash\nmake sync\n```',
                                      'F\u00fchre danach den Befehl erneut aus. Rufe danach /demo:count (in Codex: $demo:count) erneut auf.'],
        }
        for (code, language), parts in expected.items():
            with self.subTest(code=code, language=language):
                self.assertEqual('\n\n'.join(parts), self.base.render_failure(texts, code, language, 'demo', 'count', files='a, b'))

    def test_an_own_neutral_entry_of_the_same_code_replaces_the_managed_commands_and_others_stay(self):  # R30
        folder = self.own({'cause': {'en': 'x', 'de': 'y'}, 'fix': {'en': 'Please run', 'de': 'Bitte f\u00fchre aus'}}, ['git init'])
        (folder / 'plugin/neutral.json').write_text(json.dumps({'commands': {'OWN': ['git init'], 'METADATA_STALE': ['make sync-all']}}))
        texts = self.base.Texts(folder)
        self.assertEqual({**SYNC_COMMANDS, 'UNKNOWN': ['make verify'], 'METADATA_STALE': ['make sync-all'], 'CATALOG_STALE': ['make sync'], 'OWN': ['git init']}, texts.neutral('commands'))
        self.assertIn('```bash\nmake sync-all\n```', self.base.render_failure(texts, 'METADATA_STALE', 'en', 'demo', 'count', files='a'))
        self.assertIn('```bash\nmake sync\n```', self.base.render_failure(texts, 'CATALOG_STALE', 'en', 'demo', 'count', files='a'))

    def test_the_managed_neutral_commands_work_without_a_plugin_neutral_file(self):  # R30
        folder = self.own({'cause': {'en': 'x', 'de': 'y'}, 'fix': {'en': 'Please run', 'de': 'Bitte f\u00fchre aus'}})
        self.assertEqual({**SYNC_COMMANDS, 'UNKNOWN': ['make verify'], 'METADATA_STALE': ['make sync'], 'CATALOG_STALE': ['make sync']}, self.base.Texts(folder).neutral('commands'))

    def test_missing_or_damaged_texts_give_the_emergency_message_never_an_error(self):
        entry = {'cause': {'en': 'x', 'de': 'y'}, 'fix': {'en': 'Please z', 'de': 'Bitte w'}}
        damaged = [self.own(entry) for _ in range(4)]
        (damaged[0] / 'base/de.json').unlink()
        (damaged[1] / 'plugin/de.json').write_text('not json')
        (damaged[2] / 'plugin/de.json').write_text(json.dumps({'layout': {}}))  # the layout is managed
        (damaged[3] / 'plugin/de.json').write_text(json.dumps({'failures': {'OWN': {'cause': 'y'}}}))
        for folder in damaged:
            text = self.base.render_failure(self.base.Texts(folder), 'OWN', 'de', 'demo', 'count')
            first, second = text.split('\n\n')
            self.assertIn('because the message texts of the plugin cannot be read', first)
            self.assertTrue(second.endswith('Then call /demo:count (in Codex: $demo:count) again.'), text)

    def test_a_failure_no_script_reported_has_a_finished_text_that_claims_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(0, self.base.main(['--skill', 'count', '--message-language', 'de'], out, err, self.base.Texts(SHARED / 'messages'), 'demo'))
        self.assertIn('Die Aktion count konnte nicht abgeschlossen werden, weil die Ursache nicht bekannt ist', out.getvalue())
        self.assertIn('Ob etwas geändert wurde, ist nicht bekannt.', out.getvalue())
        self.assertNotIn('Es wurde nichts geändert', out.getvalue())
        self.assertEqual(1, self.base.main(['--message-language', 'en'], io.StringIO(), err, self.base.Texts(SHARED / 'messages'), 'demo'))
        self.assertIn('incomplete or contains an unknown option', err.getvalue())

    def test_a_stop_says_was_stopped_and_a_named_change_replaces_nothing_was_changed(self):
        text = self.base.render_failure(self.base.Texts(SHARED / 'messages'), 'UNKNOWN', 'en', 'demo', 'count', changed='The language you chose was saved.', stopped=True)
        self.assertTrue(text.startswith('The count action was stopped, because the cause is not known (an unexpected error). The language you chose was saved.'))

    def test_the_plugin_name_comes_from_plugin_json_never_from_a_constant(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'skills/x/scripts').mkdir(parents=True)
            self.assertIsNone(self.base.plugin_name_from(root / 'skills/x/scripts/a.py'))
            (root / 'plugin.json').write_text(json.dumps({'name': 'word-counter'}))
            self.assertEqual('word-counter', self.base.plugin_name_from(root / 'skills/x/scripts/a.py'))
            (root / 'plugin.json').write_text(json.dumps({'name': 'renamed'}))
            self.assertEqual('renamed', self.base.plugin_name_from(root / 'skills/x/scripts/a.py'))

    def test_the_plugin_name_is_found_in_a_package_with_only_the_codex_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'skills/x/scripts').mkdir(parents=True)
            (root / '.codex-plugin').mkdir()
            (root / '.codex-plugin/plugin.json').write_text(json.dumps({'name': 'paper-boat'}))
            self.assertEqual('paper-boat', self.base.plugin_name_from(root / 'skills/x/scripts/a.py'))
            (root / '.claude-plugin').mkdir()
            (root / '.claude-plugin/plugin.json').write_text(json.dumps({'name': 'claude-first'}))
            self.assertEqual('claude-first', self.base.plugin_name_from(root / 'skills/x/scripts/a.py'))

    def test_every_failure_code_of_the_language_helper_is_worded_in_the_base_texts(self):
        codes = set(re.findall(r"OperatorLanguageError\('([A-Z_]+)'", (SYNC / 'operator_language.py').read_text()))
        self.assertTrue(codes)
        for language in ('de', 'en'):
            self.assertLessEqual(codes, set(self.base.Texts(SHARED / 'messages').failures(language)))

    def test_the_helper_prints_a_finished_message_in_the_requested_language_and_no_raw_text(self):
        with tempfile.TemporaryDirectory() as raw:
            directory = str(Path(raw).resolve())  # the helper refuses a path that contains a link
            result = subprocess.run([sys.executable, '-B', '-I', str(SYNC / 'operator_language.py'), '--root', directory,
                                     '--set', 'not valid', '--skill', 'count', '--message-language', 'de'], capture_output=True, text=True)
            self.assertEqual((1, ''), (result.returncode, result.stdout))
            self.assertIn('Die Aktion count konnte nicht abgeschlossen werden, weil das Sprachkürzel nicht gültig ist.', result.stderr)
            self.assertNotIn('Traceback', result.stderr)
            self.assertFalse((Path(directory) / '.project').exists())

    def test_the_frame_falls_back_to_the_saved_language_and_takes_what_was_changed_as_a_fact(self):
        base, texts = self.base, self.base.Texts(self.own({'cause': {'en': 'x', 'de': 'y'}, 'fix': {'en': 'Please z', 'de': 'Bitte w'}}))
        for language, sentence in (('en', 'The language was saved.'), ('de', 'Die Sprache wurde gespeichert.')):
            data = json.loads((texts.folder / 'plugin' / (language + '.json')).read_text())
            data['changed'] = {'language': sentence}
            (texts.folder / 'plugin' / (language + '.json')).write_text(json.dumps(data), encoding='utf-8')
        def configure(parser):
            parser.add_argument('--changed')
        def raising(code, **facts):
            def body(args, language, out):
                raise base.Failure(code, **facts)
            return body
        def call(argv, body, saved):
            err = io.StringIO()
            self.assertEqual(1, base.run('count', argv, 'demo', io.StringIO(), err, configure, body, texts, saved_language=saved))
            return err.getvalue()
        self.assertIn('weil y.', call([], raising('OWN'), lambda args: 'de'))
        self.assertIn('because x.', call([], raising('OWN'), lambda args: None))
        self.assertIn('because x.', call(['--message-language', 'en'], raising('OWN'), lambda args: 'de'))
        self.assertIn('because x. The language was saved.', call(['--changed', 'language'], raising('OWN'), None))
        self.assertIn('because x. Die Sprache wurde gespeichert.'.replace('because x', 'weil y').replace(' Die', ' Die'),
                      call(['--message-language', 'de'], raising('OWN', changed='language'), None))
        self.assertIn('Whether anything was changed is not known.', call([], raising('UNKNOWN'), None))
        self.assertIn('Nothing was changed.', call([], raising('UNKNOWN', changed='none'), None))
        self.assertIn('was stopped', call([], raising('OWN', stopped=True), None))

    def test_the_command_frame_prints_finished_messages_and_never_raw_errors(self):
        import io
        base = self.base
        def configure(parser):
            parser.add_argument('--name', required=True)
        def body(args, language, out):
            if args.name == 'bad':
                raise base.Failure('LANGUAGE_TAG_INVALID')
            if args.name == 'boom':
                raise RuntimeError('raw internal text 17')
            out.write('ok ' + args.name + ' ' + language + '\\n')
        for argv, status, in_out, in_err in ((['--name', 'a', '--message-language', 'de'], 0, 'ok a de', ''),
                                             (['--name', 'bad', '--message-language', 'de'], 1, '', 'weil das Sprachkürzel nicht gültig ist'),
                                             (['--name', 'boom'], 1, '', 'because the cause is not known'),
                                             (['--message-language', 'de'], 1, '', 'weil der Aufruf unvollständig ist'),
                                             (['--unknown'], 1, '', 'because the call is incomplete')):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(status, base.run('count', argv, 'demo', out, err, configure, body, base.Texts(SHARED / 'messages')), argv)
            self.assertIn(in_out, out.getvalue())
            self.assertIn(in_err, err.getvalue())
            self.assertNotIn('raw internal text', err.getvalue())
            self.assertNotIn('Traceback', err.getvalue())

    def test_the_manager_ships_byte_identical_copies(self):
        for name in ('scripts/messages_base.py', 'scripts/operator_language.py', 'messages/base/de.json', 'messages/base/en.json', 'messages/base/neutral.json'):
            self.assertEqual((SHARED / name).read_bytes(), (ROOT / 'skills/_shared' / name).read_bytes(), name)


if __name__ == '__main__':
    unittest.main()

"""R53, R26: a failure of the documentation settings is its finished message, in the language of the person; the check reports the
same message in English as its finding. Fictional repositories in temporary folders; the real scripts run unchanged."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / 'skills/_shared/templates/plugin/sync'


class DocumentationMessageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / 'plugin'
        shutil.copytree(TEMPLATE / 'scripts', self.root / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(TEMPLATE / 'skills/_shared', self.root / 'skills/_shared', ignore=shutil.ignore_patterns('__pycache__', 'references'))
        (self.root / 'docs').mkdir()
        self.settings = self.root / 'docs/documentation.json'
        self.source = self.root.parent / 'source'
        self.source.mkdir()
        (self.source / 'SKILL.md').write_text('---\nname: fictional-demo\n---\n# Demo\nA fictional test skill.\n')

    def check(self, content):
        self.settings.write_text(json.dumps(content))
        result = subprocess.run([sys.executable, '-B', 'scripts/verify/docs.py', '--source', str(self.root)], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)['warnings']

    def test_the_check_reports_each_settings_problem_as_its_finished_message_in_english(self):
        path = str(self.settings)
        cases = (({'schema_version': True, 'documentation': {'languages': ['en'], 'default_language': 'en'}},
                  'The docs action could not be completed, because the file %s has a content this version does not read. Nothing was changed.\n\n'
                  'Please bring the file to the current format (it is never converted automatically).' % path),
                 ({'schema_version': 1, 'documentation': {'languages': ['fr'], 'default_language': 'fr'}},
                  'The docs action could not be completed, because the documentation languages are not valid. Nothing was changed.\n\n'
                  'Please select unique languages from de and en and a default language among them.'),
                 ({'schema_version': 1, 'source_skill': 'x', 'documentation': {'languages': ['en'], 'default_language': 'en'}},
                  'The docs action could not be completed, because %s still holds a setting for a single source skill, which this version does not read. Nothing was changed.\n\n'
                  'Please remove that setting; the documentation reads every skill of the repository.' % path),
                 ({'schema_version': 1, 'extra_sources': ['missing.md'], 'documentation': {'languages': ['en'], 'default_language': 'en'}},
                  'The docs action could not be completed, because %s points to missing.md, which is missing or outside the repository. Nothing was changed.\n\n'
                  'Please correct or remove that pointer.' % path))
        for content, expected in cases:
            with self.subTest(content=content):
                self.assertEqual([expected], self.check(content))

    def test_a_duplicate_entry_in_the_settings_is_reported_as_an_ambiguous_file(self):
        self.settings.write_text('{"schema_version": 1, "schema_version": 1}')
        result = subprocess.run([sys.executable, '-B', 'scripts/verify/docs.py', '--source', str(self.root)], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(['The docs action could not be completed, because the file %s contains an entry twice or a number that cannot be kept exactly. Nothing was changed.\n\n'
                          'Please correct the file so that every entry appears once and numbers are written plainly. Then run the command again.' % self.settings], json.loads(result.stdout)['warnings'])

    def test_the_generator_stops_with_the_finished_message_in_the_language_of_the_person(self):
        self.settings.write_text(json.dumps({'schema_version': 1, 'documentation': {'languages': ['en'], 'default_language': 'en'}}))
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'skills/_shared/scripts/documentation.py'), 'scaffold', '--source', str(self.source),
                                 '--output', str(self.root), '--languages', 'de', 'en', '--message-language', 'de'], capture_output=True, text=True)
        self.assertEqual(1, result.returncode)
        self.assertEqual('', result.stdout)
        self.assertEqual('Die Aktion docs konnte nicht abgeschlossen werden, weil die gewählten Sprachen von denen in %s abweichen. Es wurde nichts geändert.\n\n'
                         'Bitte verwende die eingetragenen Sprachen oder ändere den Eintrag zuerst selbst. Rufe danach /plugin-manager:docs (in Codex: $plugin-manager:docs) erneut auf.\n' % self.settings,
                         result.stderr)


if __name__ == '__main__':
    unittest.main()

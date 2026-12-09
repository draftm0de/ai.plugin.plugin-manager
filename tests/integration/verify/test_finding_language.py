"""R51, R37, R26: the findings of the check scripts are worded in the message language of the call, from the message texts; the real
scripts run unchanged on fictional repositories in temporary folders."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
# the scripts also print GitHub annotations when this variable is set, as it is on the CI runner: the tests read the plain result
ENV = {name: value for name, value in os.environ.items() if name != 'GITHUB_ACTIONS'}
TEMPLATE = ROOT / 'skills/_shared/templates/plugin/sync'


class FindingLanguageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / 'plugin'
        shutil.copytree(TEMPLATE / 'scripts', self.root / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(TEMPLATE / 'skills/_shared', self.root / 'skills/_shared', ignore=shutil.ignore_patterns('__pycache__', 'references'))

    def run_check(self, script, *arguments):
        result = subprocess.run([sys.executable, '-B', f'scripts/verify/{script}.py', '--source', str(self.root), *arguments],
                                cwd=self.root, capture_output=True, text=True, env=ENV)
        return result.returncode, json.loads(result.stdout)

    def test_the_documentation_check_words_a_missing_page_in_the_language_of_the_call(self):
        (self.root / 'docs').mkdir()
        (self.root / 'docs/documentation.json').write_text(json.dumps({'schema_version': 1, 'documentation': {'languages': ['en'], 'default_language': 'en'}}))
        for arguments, page, call in ((('--message-language', 'de'), 'docs/en/development.md: Seite fehlt', 'Rufe /plugin-manager:docs (in Codex: $plugin-manager:docs) auf, um die fehlenden Seiten anzulegen; die Texte schreibst du selbst.'),
                                      ((), 'docs/en/development.md: missing page', 'Run /plugin-manager:docs (in Codex: $plugin-manager:docs) to create the missing pages; write the texts yourself.')):
            with self.subTest(arguments=arguments):
                code, result = self.run_check('docs', *arguments)
                self.assertEqual(0, code)
                self.assertIn(page, result['warnings'])
                self.assertEqual(call, result['next'])

    def test_the_scope_check_words_its_finding_and_limitations_in_the_language_of_the_call(self):
        for arguments, reason, limitation in ((('--message-language', 'de'), 'Es liegt kein lesbares vereinbartes Ziel vor.', 'Nachweis-Verweise und Hashes belegen weder die Erfüllung einer Anforderung noch bestandene Tests.'),
                                              ((), 'No readable agreed target is available.', 'Evidence pointers and hashes do not prove requirement fulfillment or passing tests.')):
            with self.subTest(arguments=arguments):
                code, result = self.run_check('scope', *arguments)
                self.assertEqual(1, code)
                first = next(item for item in result['findings'] if item['code'] == 'scope_unavailable')
                self.assertEqual(reason, first['reason'])
                self.assertEqual(limitation, result['limitations'][0])


if __name__ == '__main__':
    unittest.main()

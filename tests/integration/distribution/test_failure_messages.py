"""R26: the scripts delivered to plugin and marketplace repositories end a failure as its finished message (code, both languages),
never as raw error text, a traceback or an argparse usage. Fictional repositories in temporary folders; the real scripts run unchanged."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / 'skills/_shared/templates'


def copy_kind(kind, target):
    """What a repository of this kind holds of the delivered files: its scripts and the shared texts of its failures."""
    shutil.copytree(TEMPLATES / kind / 'sync/scripts', target / 'scripts', ignore=shutil.ignore_patterns('__pycache__', 'run_tests.py'))
    shutil.copytree(TEMPLATES / kind / 'sync/skills/_shared', target / 'skills/_shared', ignore=shutil.ignore_patterns('__pycache__', 'references'))


def run(root, script, *args):
    return subprocess.run([sys.executable, '-B', 'scripts/' + script, *args], cwd=root, capture_output=True, text=True)


class DeliveredFailureMessageTests(unittest.TestCase):
    def folder(self, kind):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        copy_kind(kind, root)
        return root

    def assert_finished(self, result, first_sentence, second_start):
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual('', result.stdout)
        self.assertEqual((first_sentence, True), (result.stderr.split('\n\n')[0], result.stderr.split('\n\n')[1].startswith(second_start)), result.stderr)
        for raw in ('Traceback', 'ERROR:', 'usage:', 'ValueError'):
            self.assertNotIn(raw, result.stderr)

    def test_a_plugin_that_pins_a_version_is_stopped_with_its_message_in_both_languages(self):  # plugin.py
        root = self.folder('plugin')
        (root / 'skills/example').mkdir(parents=True)
        (root / 'skills/example/SKILL.md').write_text('---\nname: example\ndescription: Fictional.\n---\n# Example\n')
        (root / 'plugin.json').write_text(json.dumps({'name': 'fictional', 'description': 'Fictional', 'version': '1.0.0'}))
        path = root / 'plugin.json'
        self.assert_finished(run(root, 'plugin.py', 'check'),
                             'The check action could not be completed, because %s pins a version, but a plugin repository is distributed by its commits. Nothing was changed.' % path,
                             'Please remove the version from that file. Then run the command again.')
        self.assert_finished(run(root, 'plugin.py', 'sync', '--message-language', 'de'),
                             'Die Aktion sync konnte nicht abgeschlossen werden, weil %s eine Version festlegt, ein Plugin-Repository aber über seine Commits verteilt wird. Es wurde nichts geändert.' % path,
                             'Bitte entferne die Version aus dieser Datei. Führe danach den Befehl erneut aus.')

    def test_stale_host_files_name_the_files_and_an_invalid_call_is_the_finished_message_with_exit_1(self):  # plugin.py
        root = self.folder('plugin')
        (root / 'skills/example').mkdir(parents=True)
        (root / 'skills/example/SKILL.md').write_text('---\nname: example\ndescription: Fictional.\n---\n# Example\n')
        (root / 'plugin.json').write_text(json.dumps({'name': 'fictional', 'description': 'Fictional'}))
        self.assert_finished(run(root, 'plugin.py', 'check'),
                             'The check action could not be completed, because the committed host files are missing or out of date (.claude-plugin/plugin.json). Nothing was changed.',
                             'Please generate them again by running this command in a terminal in the repository folder:')
        self.assertFalse((root / '.claude-plugin').exists())  # a check writes nothing
        self.assertEqual(0, run(root, 'plugin.py', 'sync').returncode)
        self.assertEqual(0, run(root, 'plugin.py', 'check').returncode)
        self.assert_finished(run(root, 'plugin.py', 'build'),
                             'The sync action could not be completed, because the call is incomplete or contains an unknown option. Nothing was changed.',
                             'Please repeat the call as the skill describes it.')

    def test_a_marketplace_entry_that_embeds_a_plugin_and_stale_catalogs_are_stopped_with_their_messages(self):  # marketplace.py
        root = self.folder('marketplace')
        entry = {'name': 'fictional-plugin', 'displayName': 'Fictional', 'description': 'Fictional plugin',
                 'repository': 'https://github.com/example/fictional-plugin.git'}
        config = {'name': 'fictional-market', 'displayName': 'Fictional Market', 'owner': {'name': 'Fixture'}, 'plugins': [dict(entry, path='./plugins/x')]}
        (root / 'marketplace.json').write_text(json.dumps(config))
        self.assert_finished(run(root, 'marketplace.py', 'sync'),
                             'The sync action could not be completed, because an entry in %s embeds a plugin folder, but a marketplace embeds no plugin. Nothing was changed.' % (root / 'marketplace.json'),
                             'Please name the separate GitHub repository of that plugin instead.')
        config['plugins'] = [entry]
        (root / 'marketplace.json').write_text(json.dumps(config))
        self.assert_finished(run(root, 'marketplace.py', 'check'),
                             'The check action could not be completed, because the catalogs of the marketplace are missing or out of date (.claude-plugin/marketplace.json, .agents/plugins/marketplace.json). Nothing was changed.',
                             'Please generate them again by running this command in a terminal in the repository folder:')
        config['plugins'] = [{'name': 'fictional-plugin', 'repository': entry['repository']}]
        (root / 'marketplace.json').write_text(json.dumps(config))
        self.assert_finished(run(root, 'marketplace.py', 'check', '--message-language', 'de'),
                             'Die Aktion check konnte nicht abgeschlossen werden, weil die Datei %s einen Inhalt hat, den diese Version nicht liest. Es wurde nichts geändert.' % (root / 'marketplace.json'),
                             'Bitte bringe die Datei auf das aktuelle Format (sie wird nie automatisch umgewandelt).')

    def test_a_missing_local_checkout_is_stopped_with_its_message(self):  # local_plugins.py
        root = self.folder('marketplace')
        entry = {'name': 'fictional-plugin', 'displayName': 'Fictional', 'description': 'Fictional plugin',
                 'repository': 'https://github.com/example/fictional-plugin.git'}
        (root / 'marketplace.json').write_text(json.dumps({'name': 'fictional-market', 'displayName': 'Fictional Market',
                                                           'owner': {'name': 'Fixture'}, 'plugins': [entry]}))
        self.assert_finished(run(root, 'local_plugins.py', 'install-local', '--dry-run'),
                             'The install-local action could not be completed, because no local folder is recorded for the plugin fictional-plugin in %s. Nothing was changed.' % (root / '.local/marketplace.json'),
                             'Please run /plugin-manager:setup (in Codex: $plugin-manager:setup) in this marketplace to record it, or enter the folder in that file yourself.')
        self.assert_finished(run(root, 'local_plugins.py', 'install-local', '--target', 'other'),
                             'The install-local action could not be completed, because the call is incomplete or contains an unknown option. Nothing was changed.',
                             'Please repeat the call as the skill describes it.')

    def assert_finding(self, result, message):
        """A check of a wrong or unclear repository stays a result (exit 1) whose finding is the finished message."""
        self.assertEqual((1, ''), (result.returncode, result.stderr))
        report = json.loads(result.stdout)
        self.assertFalse(report['valid'])
        self.assertEqual([message], report['errors'])

    def test_a_repository_kind_that_is_missing_unclear_or_wrong_is_a_finding_with_its_finished_message_in_every_check(self):  # verify/structure.py, verify/standards.py
        for kind in ('plugin', 'marketplace'):
            root = self.folder(kind)
            both, none, missing = root / 'both', root / 'none', root / 'missing'
            both.mkdir()
            (both / 'plugin.json').write_text('{}')
            (both / 'marketplace.json').write_text('{}')
            none.mkdir()
            for script in ('verify/structure.py', 'verify/standards.py'):
                with self.subTest(kind=kind, script=script):
                    self.assert_finding(run(root, script, '--source', str(missing)),
                                        'The verify action could not be completed, because the repository folder %s does not exist. Nothing was changed.\n\n'
                                        'Please name the folder of an existing plugin or marketplace repository.' % missing)
                    for folder in (both, none):
                        self.assert_finding(run(root, script, '--source', str(folder)),
                                            'The verify action could not be completed, because the folder %s holds either both or neither of a plugin file and a marketplace file, so it is not clear which kind of repository it is. Nothing was changed.\n\n'
                                            'Please name the exact folder of one plugin repository or one marketplace repository and say which kind it is.' % folder)
                    self.assert_finding(run(root, script, '--source', str(none), '--kind', 'plugin'),
                                        'The verify action could not be completed, because the folder %s holds no plugin file, but a plugin repository was requested. Nothing was changed.\n\n'
                                        'Please name the folder of a plugin repository or ask for the marketplace kind.' % none)
                    self.assert_finding(run(root, script, '--source', str(none), '--kind', 'marketplace', '--message-language', 'de'),
                                        'Die Aktion verify konnte nicht abgeschlossen werden, weil der Ordner %s keine Marketplace-Datei enthält, obwohl ein Marketplace-Repository verlangt wurde. Es wurde nichts geändert.\n\n'
                                        'Bitte gib den Ordner eines Marketplace-Repositorys an oder verlange ein Plugin-Repository.' % none)


if __name__ == '__main__':
    unittest.main()

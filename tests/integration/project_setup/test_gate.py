"""R23 state rule: the read-only `gate` answers whether a writing skill (docs, modify, review) may start."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.integration.project_setup.test_sync import SyncBase
from tests.support.project_setup_fixture import tree


class GateTests(SyncBase):
    def test_gate_is_closed_before_the_workpackage_is_ready_and_writes_nothing(self):
        self.box.unconfigure()
        before = tree(self.box.project)
        code, data, result = self.box.call('gate', '--action', 'docs')
        self.assertEqual(1, code, result.stderr + result.stdout)
        self.assertEqual((False, 'language'), (data['ready'], data['next']))
        self.assertTrue(data['reason'])
        self.assertEqual('The docs action was stopped, because this folder is not set up yet, or only partly (the language is not set yet). Nothing was changed.\n\nPlease run /plugin-manager:setup (in Codex: $plugin-manager:setup) first. Then call /plugin-manager:docs (in Codex: $plugin-manager:docs) again.', data['message'])
        self.assertEqual(before, tree(self.box.project))

    def test_review_writes_nothing_while_the_gate_is_closed(self):  # R60
        self.box.unconfigure()
        before = tree(self.box.project)
        code, data, result = self.box.call('gate', '--action', 'review')
        self.assertEqual((1, False), (code, data['ready']), result.stderr + result.stdout)
        self.assertTrue(data['message'].startswith('The review action was stopped'))
        self.assertIn('/plugin-manager:setup', data['message'])
        self.assertEqual(before, tree(self.box.project))

    def test_review_may_write_when_the_gate_is_open(self):  # R60
        self.setup_all()
        code, data, result = self.box.call('gate', '--action', 'review')
        self.assertEqual((0, True), (code, data['ready']), result.stderr + result.stdout)

    def test_review_never_resolves_in_the_installation_of_the_running_manager(self):  # R60
        root = Path(__file__).resolve().parents[3]
        done = subprocess.run([sys.executable, '-B', str(root / 'skills/setup/scripts/setup_state.py'), 'gate', '--target', str(root),
                               '--plugin', 'plugin-manager', '--action', 'review'], capture_output=True, text=True)
        data = json.loads(done.stdout)
        self.assertEqual((1, False, 'stop'), (done.returncode, data['ready'], data['next']))
        self.assertIn('installation of the running Plugin Manager', data['detail'])

    def test_gate_names_the_open_flow_for_every_state_before_ready(self):
        self.assertEqual(0, self.box.call('language', '--language', 'de')[0])
        code, data, _ = self.box.call('gate', '--action', 'docs')
        self.assertEqual((1, False, 'skeleton'), (code, data['ready'], data['next']))

    def test_gate_is_open_when_configured_and_in_sync(self):
        self.setup_all()
        code, data, result = self.box.call('gate', '--action', 'docs')
        self.assertEqual((0, True, 'ready'), (code, data['ready'], data['next']), result.stderr + result.stdout)
        self.assertIsNone(data['message'])  # nothing to report when the gate is open

    def test_gate_stays_closed_while_a_sync_decision_is_open(self):
        self.setup_all()
        (self.p / 'alpha.md').write_bytes(b'# local change\n')
        self.box.set_template('alpha.md', b'# alpha v2\n')
        before = tree(self.p)
        code, data, _ = self.box.call('gate', '--action', 'docs')
        self.assertEqual((1, False, 'sync'), (code, data['ready'], data['next']))
        self.assertEqual(before, tree(self.p))

    def test_the_message_names_the_gated_skill_and_has_the_same_structure_for_every_cause(self):
        shapes = set()
        for action in ('docs', 'modify', 'review'):  # R60: review asks the gate before it writes
            code, data, _ = self.box.call('gate', '--action', action)
            self.assertEqual(1, code)
            self.assertTrue(data['message'].startswith('The ' + action + ' action was stopped, because this folder is not set up yet'))
            shapes.add(re.sub(r'\(.*?\)', '(...)', data['message']).replace(action, '<action>'))
        self.assertEqual(1, len(shapes))
        self.assertIn('\n\nPlease run /plugin-manager:setup (in Codex: $plugin-manager:setup) first.', data['message'])
        for call in (('gate', '--action', 'verify'), ('gate',)):  # only gated skills are known; a message always names the action
            code, out, err = self.box.fails(*call)
            self.assertEqual((1, ''), (code, out))
            self.assertIn('the call is incomplete or contains an unknown option', err)

    def test_the_message_comes_in_the_requested_language_else_the_saved_one_else_english(self):  # R26
        code, data, _ = self.box.call('gate', '--action', 'docs', '--message-language', 'de')
        self.assertEqual('Die Aktion docs wurde abgebrochen, weil dieser Ordner noch nicht oder nur teilweise eingerichtet ist (die Sprache ist noch nicht gesetzt). Es wurde nichts geändert.\n\nBitte führe zuerst /plugin-manager:setup (in Codex: $plugin-manager:setup) aus. Rufe danach /plugin-manager:docs (in Codex: $plugin-manager:docs) erneut auf.', data['message'])
        self.assertTrue(self.box.call('gate', '--action', 'docs')[1]['message'].startswith('The docs action was stopped'))  # nothing saved: English
        self.setup_all()
        self.assertEqual(0, self.box.call('gate', '--action', 'docs')[0])

    def test_gate_reports_conflicts_as_closed(self):
        self.setup_all()
        (self.p / '.project/plugins/plugin-manager/config.json').write_text('{bad')
        code, data, _ = self.box.call('gate', '--action', 'docs', '--message-language', 'en')
        self.assertEqual((1, False, 'stop'), (code, data['ready'], data['next']))
        self.assertIn('because this folder is not set up yet, or only partly (something in this folder blocks the setup)', data['message'])
        self.assertIn('configuration evidence', data['detail'])  # the technical detail is kept, but stays out of the message
        self.assertNotIn('evidence', data['message'])


if __name__ == '__main__':
    unittest.main()

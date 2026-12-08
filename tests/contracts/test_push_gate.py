"""R67: texts, hook and managed delivery of the pre-push gate: every code is worded in both languages, the hook is executable and
the managed copies agree with the Manager's own."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
SYNC = ROOT / 'skills/_shared/templates/plugin/sync'
FORBIDDEN = re.compile(r'\b(exit|json|stderr|traceback|schema|evidence|hash|lock|manifest|migration|generator|push_gate|verify\.py)\b', re.I)
sys.path.insert(0, str(SYNC / 'skills/_shared/scripts'))
import messages_base  # noqa: E402


def codes():
    return sorted(set(re.findall(r"failure\('(PUSH_[A-Z_]+)'", (SYNC / 'scripts/push_gate.py').read_text(encoding='utf-8'))))


class PushGateContracts(unittest.TestCase):
    def test_every_code_the_gate_raises_is_worded_in_both_languages_in_the_message_layout(self):
        self.assertEqual(['PUSH_CHECKS_FAILED', 'PUSH_EXPORT_ATTRIBUTES', 'PUSH_FINDING_CONFIRMED', 'PUSH_GIT_FAILED', 'PUSH_INPUT_INVALID', 'PUSH_REPORT_UNSUPPORTED',
                          'PUSH_REVIEW_MISSING', 'PUSH_REVIEW_NOT_COVERING'], codes())
        texts = messages_base.Texts(SYNC / 'skills/_shared/messages')
        for code in codes():
            for language, stopped, please in (('en', 'was stopped, because', 'Please'), ('de', 'wurde abgebrochen, weil', 'Bitte')):
                with self.subTest(code=code, language=language):
                    self.assertIn(code, texts.failures(language))
                    text = messages_base.render_failure(texts, code, language, None, 'push', stopped=True, path='/p/review', commit='abc', findings='1.1')
                    first, second = text.split('\n\n')
                    self.assertIn(stopped, first)
                    self.assertTrue(second.startswith(please), text)
                    self.assertNotIn('{', text)
                    self.assertIsNone(FORBIDDEN.search(text), text)
                    self.assertNotIn('\n', first + second)

    def test_a_fix_names_both_call_forms_of_the_skill_it_points_to(self):
        texts = messages_base.Texts(SYNC / 'skills/_shared/messages')
        for language in ('de', 'en'):
            for code in ('PUSH_REVIEW_MISSING', 'PUSH_REVIEW_NOT_COVERING', 'PUSH_FINDING_CONFIRMED', 'PUSH_CHECKS_FAILED', 'PUSH_REPORT_UNSUPPORTED'):
                fix = texts.failures(language)[code]['fix']
                self.assertRegex(fix, r'/plugin-manager:(review|verify) \((in Codex|in Codex): \$plugin-manager:(review|verify)\)', code)

    def test_the_endings_say_that_after_a_commit_the_review_runs_again(self):
        for language, words in (('en', 'run the review again'), ('de', 'Prüfung bei sauberer Arbeitskopie erneut')):
            data = json.loads((SYNC / 'skills/_shared/messages/base' / (language + '.json')).read_text(encoding='utf-8'))
            for code in ('PUSH_REVIEW_MISSING', 'PUSH_FINDING_CONFIRMED'):
                self.assertIn(words, data['failures'][code]['after'], (language, code))

    def test_the_notice_for_open_findings_exists_in_both_languages_with_the_same_placeholder(self):
        for language in ('de', 'en'):
            data = json.loads((SYNC / 'skills/_shared/messages/base' / (language + '.json')).read_text(encoding='utf-8'))
            self.assertIn('{findings}', data['notices']['push_open'])

    def test_the_hook_is_executable_and_only_hands_over_to_the_gate(self):
        for hook in (ROOT / 'githooks/pre-push', SYNC / 'githooks/pre-push'):
            self.assertTrue(os.access(hook, os.X_OK), hook)
            lines = [line for line in hook.read_text().splitlines() if line and not line.startswith('#')]
            self.assertEqual(['exec python3 -B scripts/push_gate.py --remote="$1"'], lines)

    def test_no_model_and_no_test_run_is_started_by_the_gate(self):
        source = (SYNC / 'scripts/push_gate.py').read_text(encoding='utf-8')
        for word in ('run_tests', 'unittest', 'claude', 'codex', 'model_call', 'requests', 'urllib'):
            self.assertNotIn(word, source.replace('Claude', ''), word)

    def test_the_managed_copies_are_listed_with_their_hashes_and_equal_the_manager_own_files(self):
        sync = json.loads((ROOT / 'skills/_shared/manifests/plugin.sync.json').read_text())['files']
        for relative, executable in (('githooks/pre-push', True), ('scripts/push_gate.py', False)):
            with self.subTest(file=relative):
                self.assertEqual((ROOT / relative).read_bytes(), (SYNC / relative).read_bytes())
                self.assertEqual({'sha256': hashlib.sha256((SYNC / relative).read_bytes()).hexdigest(), 'executable': executable}, sync[relative])
        for relative in ('skills/_shared/messages/base/de.json', 'skills/_shared/messages/base/en.json', 'skills/_shared/messages/base/neutral.json'):
            self.assertEqual((ROOT / relative).read_bytes(), (SYNC / relative).read_bytes())

    def test_a_marketplace_receives_neither_the_hook_nor_the_gate(self):
        sync = json.loads((ROOT / 'skills/_shared/manifests/marketplace.sync.json').read_text())['files']
        for relative in ('githooks/pre-push', 'scripts/push_gate.py'):
            self.assertNotIn(relative, sync)
            self.assertFalse((ROOT / 'skills/_shared/templates/marketplace/sync' / relative).exists())

    def test_make_install_hooks_activates_the_hooks_folder_and_names_both_hooks(self):
        makefile = (SYNC / 'Makefile').read_text()
        self.assertIn('git config core.hooksPath githooks', makefile)
        self.assertIn('pre-commit and pre-push', makefile)

    def test_the_gate_runs_the_same_checks_as_the_pre_commit_hook(self):
        commit = re.findall(r'scripts/verify/(\w+)\.py', (SYNC / 'githooks/pre-commit').read_text())
        match = re.search(r"CHECKS = \(([^)]*)\)", (SYNC / 'scripts/push_gate.py').read_text())
        self.assertEqual(commit, re.findall(r"'(\w+)'", match.group(1)))


if __name__ == '__main__':
    unittest.main()

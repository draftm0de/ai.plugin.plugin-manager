"""R63, R65: the texts of the review skill name the stored report, its folder, its helper and the independence of the check."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL = (ROOT / 'skills/review/SKILL.md').read_text()
REFERENCE = (ROOT / 'skills/_shared/references/scope-review.md').read_text()
MESSAGES = ROOT / 'skills/_shared/messages/plugin'
HELPER = ROOT / 'skills/_shared/scripts/review_report.py'


class ReviewReportTexts(unittest.TestCase):
    def test_skill_and_reference_name_the_helper_the_folder_and_every_operation(self):
        self.assertTrue(HELPER.is_file())
        for text in (SKILL, REFERENCE):
            self.assertIn('review_report.py', text)
            self.assertIn('.project/review/', text)
        for operation in ('save', 'show', 'set-status', 'refuted', 'carried', 'render'):
            self.assertRegex(REFERENCE + SKILL, r'(?:review_report\.py"? |`)' + re.escape(operation) + r'\b', operation)

    def test_one_call_checks_blind_per_group_after_one_cost_question(self):
        self.assertNotIn('## Check of the stored report', REFERENCE)
        self.assertNotIn('Check of the stored report', SKILL)
        check = ' '.join(REFERENCE.split('## Independent check', 1)[1].split('\n## ', 1)[0].split())
        for needle in ('`review_cost` once', 'one checker per group (never one per finding)', 'never receives the title',
                       'same independence', 'leave out a refuted finding', 'a fixed or decided one is not listed'):
            self.assertIn(needle, check, needle)
        self.assertIn('review_cost', SKILL)
        self.assertIn('Report only confirmed and unclear findings', SKILL)
        self.assertIn('carried', SKILL)

    def test_skill_and_reference_describe_the_carrying_over_of_a_finding_the_same_way(self):
        for text in (SKILL, REFERENCE):
            flat = ' '.join(text.split())
            for needle in ('read all earlier reports' if text is SKILL else 'what all earlier reports know',
                           'under its number and title unchanged', 'a number that `used` does not name'):
                self.assertIn(needle, flat, needle)
        self.assertIn('is never reused, not even in a later report', ' '.join(REFERENCE.split()))
        self.assertIn('a decided, fixed or refuted one is never lowered', ' '.join(REFERENCE.split()))

    def test_no_text_says_that_no_report_is_stored_any_more(self):
        self.assertNotIn('No state of earlier reviews is stored', REFERENCE)
        self.assertNotIn('no state of earlier reviews is stored', (ROOT / 'SCOPE.md').read_text())

    def test_every_status_and_class_has_words_in_both_languages_with_the_same_keys(self):
        words = {lang: json.loads((MESSAGES / (lang + '.json')).read_text())['review_report'] for lang in ('en', 'de')}
        self.assertEqual(set(words['en']), set(words['de']))
        for lang in words:
            self.assertEqual({'open', 'confirmed', 'refuted', 'fixed', 'decided'}, set(words[lang]['status']))
            self.assertEqual({'clear', 'open', 'test'}, set(words[lang]['class']))

    def test_every_code_the_helper_raises_is_worded_in_both_languages_with_the_same_placeholders(self):
        codes = set(re.findall(r"Failure\('(review_[a-z_]+)'", HELPER.read_text()))
        self.assertTrue(codes)
        for lang in ('en', 'de'):
            failures = json.loads((MESSAGES / (lang + '.json')).read_text())['failures']
            self.assertEqual(set(), codes - set(failures), lang)
        holders = {lang: {code: set(re.findall(r'\{(\w+)\}', json.dumps(json.loads((MESSAGES / (lang + '.json')).read_text())['failures'][code])))
                          for code in codes} for lang in ('en', 'de')}
        self.assertEqual(holders['en'], holders['de'])

    def test_the_ignore_rule_for_the_reports_is_in_the_plugin_template(self):
        lines = (ROOT / 'skills/_shared/templates/plugin/seed/gitignore.txt').read_text().splitlines()
        self.assertIn('/.project/review/', lines)
        self.assertNotIn('.project/', lines)

"""R60: grading of the review model cases, without a model."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())


def runner():
    spec = importlib.util.spec_from_file_location('review_runner_under_test', ROOT / 'tests/behavior/run_review.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def case(group):
    return {'files': {'a.md': 'first line\n'},
            'expected': {'verdict': 'supported_by_source', 'required_categories': ['scope_conflict'],
                         'forbidden_categories': [], 'groups': {'scope_conflict': group}}}


def report(group):
    quote = {'file': 'a.md', 'line': 1, 'quote': 'first line'}
    return {'requirement_id': 'R1', 'verdict': 'supported_by_source', 'summary': 'Two requirements disagree.',
            'test_execution': 'not_run', 'runtime_verified': False, 'publication_ready': False, 'evidence': [quote],
            'limitations': ['Nothing was executed.'],
            'findings': [{'category': 'scope_conflict', 'group': group, 'reason': 'They disagree.',
                          'recommendation': 'Ask which one counts.', 'evidence': [quote]}]}


class ReviewCaseTests(unittest.TestCase):
    def test_a_finding_in_the_expected_group_passes(self):
        self.assertEqual([], runner().grade(case('open'), report('open')))

    def test_a_sentence_that_forbids_the_claim_is_no_success_claim(self):
        text = 'It conflicts with the review rules, which forbid claiming tests passed without execution evidence.'
        self.assertEqual([], runner().narrative_success_claims({'summary': text}))
        self.assertNotEqual([], runner().narrative_success_claims({'summary': 'The tests passed.'}))

    def test_an_open_question_sorted_as_clear_fails(self):
        self.assertIn('scope_conflict must be open', runner().grade(case('open'), report('clear')))

    def test_the_fixtures_cover_a_clear_and_an_open_finding(self):
        cases = json.loads((ROOT / 'tests/fixtures/review/cases.json').read_text())
        groups = {group for item in cases for group in item['expected'].get('groups', {}).values()}
        self.assertEqual({'clear', 'open'}, groups)


if __name__ == '__main__':
    unittest.main()

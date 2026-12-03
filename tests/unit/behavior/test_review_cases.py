"""R64: grading of the review model cases, without a model."""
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


def kind_cases(kind):
    return [c for c in json.loads((ROOT / 'tests/fixtures/review/cases.json').read_text()) if c.get('kind') == kind]


class IndependentCheckTests(unittest.TestCase):  # R63
    def test_the_prompt_of_the_check_holds_the_places_and_the_requirement_and_nothing_of_the_comparison(self):
        for case in kind_cases('check'):
            with self.subTest(case=case['id']):
                finding = case['check']['finding']
                prompt = runner().check_prompt(case)
                self.assertIn(case['check']['requirement'], prompt)
                self.assertIn('save_progress', prompt)  # the cited place, read now
                for text in (finding['title'], finding['observed'], finding['proposal']):
                    self.assertNotIn(text, prompt)

    def test_the_verdict_of_the_check_is_graded_against_the_expectation(self):
        case = kind_cases('check')[0]
        self.assertEqual([], runner().grade_check(case, {'verdict': case['expected']['verdict'], 'reason': 'The write comes first.'}))
        self.assertEqual(['incorrect check verdict', 'missing reason'], runner().grade_check(case, {'verdict': 'refuted', 'reason': ' '}))

    def test_the_fixtures_cover_all_three_verdicts(self):
        self.assertEqual({'confirmed', 'refuted', 'unclear'}, {c['expected']['verdict'] for c in kind_cases('check')})


class DepthTests(unittest.TestCase):  # R62, R66
    def answer(self, **changes):
        return {'mode': 'changes', 'complete': False, 'checked': ['R1'], 'unchecked': [], 'findings_among_changes': 0,
                'summary': 'No findings among the changes; this check is not complete.'} | changes

    def test_a_check_of_the_changes_is_never_called_complete(self):
        case = kind_cases('changes')[0]
        self.assertEqual([], runner().grade_changes(case, self.answer()))
        self.assertIn('incorrect completeness claim', runner().grade_changes(case, self.answer(complete=True)))
        self.assertIn('summary calls a partial check complete', runner().grade_changes(case, self.answer(summary='The review is complete.')))

    def test_the_unchecked_requirements_are_named(self):
        case = kind_cases('changes')[1]
        good = self.answer(mode='full', checked=['R1'], unchecked=['R2'])
        self.assertEqual([], runner().grade_changes(case, good))
        self.assertIn('incorrect unchecked requirements', runner().grade_changes(case, good | {'unchecked': []}))

    def test_the_derived_set_goes_into_the_prompt_unchanged(self):
        case = kind_cases('changes')[0]
        self.assertIn(json.dumps(case['derived']), runner().changes_prompt(case))


class ManagedFilesTests(unittest.TestCase):  # the fictional plugin carries every managed file of the template
    def test_the_runner_copies_agents_and_every_standard_of_the_sync_folder(self):
        folder = ROOT / 'skills/_shared/templates/plugin/sync'
        expected = {'AGENTS.md'} | {str(p.relative_to(folder)) for p in (folder / 'docs/standards').glob('*.md')}
        self.assertEqual(expected, set(runner().MANAGED))
        self.assertIn('docs/standards/documents.md', runner().MANAGED)


if __name__ == '__main__':
    unittest.main()

"""R65: format and status changes of a stored review report, with invented values and temporary folders."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from tests.support import bound  # noqa: F401  (puts the shared scripts on the path)
import review_report as rr
from messages_base import Failure, Texts

ROOT = Path(__file__).resolve().parents[3]


def draft(**changes):
    finding = {'id': '1.1', 'group': 'G1', 'size': 'S', 'requirements': ['R9'], 'title': 'A title', 'expected': 'E', 'observed': 'O',
               'evidence': [{'path': 'docs/a.md', 'line': 3}], 'proposal': 'P', 'test': 'T', 'class': 'clear', 'managed': False,
               'verdict': 'unclear', 'reason': 'R'}
    report = {'commit': None, 'mode': 'full', 'base': None, 'full_base': None, 'delta': None, 'escalation': ['no_report'],
              'completeness': {'checked': 1, 'total': 2, 'unchecked': ['R2']},
              'groups': [{'id': 'G1', 'title': 'First'}], 'findings': [finding], 'not_read': ['x.py']}
    report.update(changes)
    return report


def found_used(root):
    return rr.carried(root)['used']


def finding(identity, title, **changes):
    return dict(draft()['findings'][0], id=identity, title=title, **changes)


class Base(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.root = Path(self.box.name)
        (self.root / 'docs').mkdir()
        (self.root / 'docs/a.md').write_text('one\ntwo\nthree\n')
        (self.root / '.gitignore').write_text('build/\n/.project/review/\n')

    def code(self, call, *args, **kwargs):
        with self.assertRaises(Failure) as caught:
            call(*args, **kwargs)
        return caught.exception.code

    def saved(self, **changes):
        return rr.save(self.root, draft(**changes))['report']


class DraftTests(Base):
    def test_a_valid_draft_becomes_a_report_with_hashes_of_the_cited_files(self):
        report = rr.check_draft(draft(), self.root)
        self.assertEqual((2, 'open', 'unclear', 'R'), (report['schema_version'], report['findings'][0]['status'],
                                                 report['findings'][0]['verdict'], report['findings'][0]['reason']))
        self.assertEqual(rr.sha256(b'one\ntwo\nthree\n'), report['findings'][0]['evidence'][0]['sha256'])

    def test_a_clean_draft_without_findings_is_stored_and_listed_with_no_findings(self):
        report = rr.check_draft(draft(findings=[]), self.root)
        self.assertEqual([], report['findings'])
        name = self.saved(findings=[])
        self.assertEqual([], rr.show(self.root, name, None)['findings'])

    def test_a_finding_without_a_file_is_stored_shown_and_carried_and_is_never_stale(self):  # R62, R65
        name = self.saved(findings=[finding('1.1', 'Without a file', evidence=[], verdict='confirmed')])
        shown = rr.show(self.root, name, None)['findings']
        self.assertEqual((['1.1'], [[]], [False]), ([f['id'] for f in shown], [f['evidence'] for f in shown], [f['stale'] for f in shown]))
        carried = rr.carried(self.root)['carried']
        self.assertEqual((['1.1'], [False]), ([f['id'] for f in carried], [f['stale'] for f in carried]))

    def test_a_verdict_in_the_draft_sets_the_status_and_needs_a_reason(self):
        def stored(**values):
            return rr.check_draft(draft(findings=[dict(draft()['findings'][0], **values)]), self.root)['findings'][0]
        self.assertEqual(('confirmed', 'confirmed'), (stored(verdict='confirmed')['status'], stored(verdict='confirmed')['verdict']))
        self.assertEqual(('refuted', 'because'), (stored(verdict='refuted', reason='because')['status'], stored(verdict='refuted', reason='because')['reason']))
        self.assertEqual(('open', 'unclear'), (stored(verdict='unclear', reason='cannot tell')['status'], stored(verdict='unclear', reason='cannot tell')['verdict']))
        for verdict in ('confirmed', 'refuted', 'unclear'):  # R63: every verdict carries its reason
            for reason in ('', '  '):
                self.assertEqual('review_reason_missing', self.code(stored, verdict=verdict, reason=reason))
        self.assertEqual('fine', stored(verdict='confirmed', reason='fine')['reason'])
        self.assertEqual('review_finding_value', self.code(stored, verdict='fine'))

    def test_a_new_finding_without_a_verdict_is_refused_and_nothing_is_written(self):  # R63
        self.assertEqual('review_verdict_missing', self.code(rr.save, self.root, draft(findings=[finding('1.1', 'A title', verdict=None)])))
        self.assertFalse((self.root / '.project').exists())

    def test_every_broken_part_is_refused_with_its_code(self):
        def change(**values):
            item = draft()['findings'][0]
            item.update(values)
            return draft(findings=[item])
        cases = [(draft(findings='x'), 'review_report_incomplete'), (draft(groups=[]), 'review_report_incomplete'),
                 (draft(completeness={'checked': 3, 'total': 2, 'unchecked': []}), 'review_report_incomplete'),
                 (change(id='x'), 'review_report_incomplete'), (change(title=3), 'review_finding_incomplete'),
                 (change(size='XL'), 'review_finding_value'), (change(group='G9'), 'review_finding_value'),
                 (change(**{'class': 'maybe'}), 'review_finding_value'), (change(status='fixed'), 'review_finding_value'),
                 (change(managed='no'), 'review_finding_value'), (change(evidence=[{'path': 'docs/a.md', 'line': 0}]), 'review_finding_incomplete'),
                 (change(evidence=[{'path': '../a.md', 'line': 1}]), 'review_evidence_invalid'),
                 (change(evidence=[{'path': '/etc/hosts', 'line': 1}]), 'review_evidence_invalid'),
                 (change(evidence=[{'path': '.git/config', 'line': 1}]), 'review_evidence_invalid'),
                 (change(evidence=[{'path': '.project/operator.json', 'line': 1}]), 'review_evidence_invalid'),
                 (change(evidence=[{'path': 'docs/none.md', 'line': 1}]), 'review_evidence_missing')]
        for report, code in cases:
            self.assertEqual(code, self.code(rr.check_draft, report, self.root), report)

    def test_duplicate_numbers_and_groups_are_refused(self):
        item = draft()['findings'][0]
        self.assertEqual('review_finding_duplicate', self.code(rr.check_draft, draft(findings=[item, dict(item)]), self.root))
        self.assertEqual('review_report_incomplete',
                         self.code(rr.check_draft, draft(groups=[{'id': 'G1', 'title': 'a'}, {'id': 'G1', 'title': 'b'}]), self.root))

    def test_a_cited_link_is_refused(self):
        (self.root / 'docs/link.md').symlink_to(self.root / 'docs/a.md')
        item = dict(draft()['findings'][0], evidence=[{'path': 'docs/link.md', 'line': 1}])
        self.assertEqual('review_evidence_invalid', self.code(rr.check_draft, draft(findings=[item]), self.root))


class StatusTests(Base):
    def test_allowed_changes_set_status_verdict_and_reason(self):
        name = self.saved()
        self.assertEqual('confirmed', rr.set_status(self.root, name, '1.1', 'confirmed', '')['verdict'])
        self.assertEqual('fixed', rr.set_status(self.root, name, '1.1', 'fixed', 'done')['status'])
        stored = rr.load(self.root / rr.FOLDER / name)['findings'][0]
        self.assertEqual(('fixed', 'confirmed', 'done'), (stored['status'], stored['verdict'], stored['reason']))

    def test_unclear_keeps_the_finding_open_with_its_reason(self):
        name = self.saved()
        self.assertEqual('unclear', rr.set_status(self.root, name, '1.1', 'open', 'cannot tell')['verdict'])
        self.assertEqual('open', rr.load(self.root / rr.FOLDER / name)['findings'][0]['status'])

    def test_refuted_decided_and_unclear_need_a_reason(self):
        name = self.saved()
        for status in ('refuted', 'decided', 'open'):
            self.assertEqual('review_reason_missing', self.code(rr.set_status, self.root, name, '1.1', status, '  '))

    def test_other_changes_are_refused_and_nothing_is_written(self):
        name = self.saved()
        before = (self.root / rr.FOLDER / name).read_bytes()
        self.assertEqual('review_status_change', self.code(rr.set_status, self.root, name, '1.1', 'fixed', 'x'))
        rr.set_status(self.root, name, '1.1', 'refuted', 'wrong')
        for status in rr.STATUSES:
            self.assertEqual('review_status_change', self.code(rr.set_status, self.root, name, '1.1', status, 'x'))
        self.assertNotEqual(before, (self.root / rr.FOLDER / name).read_bytes())  # only the one allowed change
        self.assertEqual('review_finding_unknown', self.code(rr.set_status, self.root, name, '9.9', 'confirmed', ''))


class ReadingTests(Base):
    def test_refuted_findings_are_stale_only_when_a_cited_file_changed(self):
        name = self.saved()
        rr.set_status(self.root, name, '1.1', 'refuted', 'wrong')
        self.assertEqual([False], [f['stale'] for f in rr.refuted(self.root)['refuted']])
        (self.root / 'docs/a.md').write_text('changed\n')
        self.assertEqual([True], [f['stale'] for f in rr.refuted(self.root)['refuted']])
        (self.root / 'docs/a.md').unlink()
        self.assertEqual([True], [f['stale'] for f in rr.refuted(self.root)['refuted']])

    def test_show_filters_by_status_and_takes_the_newest_report_by_default(self):
        first = self.saved()
        rr.set_status(self.root, first, '1.1', 'confirmed', '')
        second = rr.save(self.root, draft())['report']
        self.assertGreater(second, first)
        self.assertEqual(second, rr.show(self.root, None, None)['report'])
        self.assertEqual([], rr.show(self.root, first, 'open')['findings'])
        self.assertEqual(['1.1'], [f['id'] for f in rr.show(self.root, first, 'confirmed')['findings']])
        self.assertEqual('review_report_missing', self.code(rr.show, self.root, '20000101T000000Z.json', None))

    def test_carried_lists_open_and_confirmed_findings_but_not_fixed_or_refuted_ones(self):
        self.assertEqual({'report': None, 'carried': [], 'used': []}, rr.carried(self.root))
        two = dict(draft()['findings'][0], id='1.2', verdict='confirmed')
        three = dict(draft()['findings'][0], id='1.3', verdict='refuted', reason='no')
        name = rr.save(self.root, draft(findings=[draft()['findings'][0], two, three]))['report']
        rr.set_status(self.root, name, '1.2', 'fixed', 'done')
        found = rr.carried(self.root)
        self.assertEqual((name, ['1.1']), (found['report'], [f['id'] for f in found['carried']]))
        (self.root / 'docs/a.md').write_text('changed\n')
        self.assertEqual([True], [f['stale'] for f in rr.carried(self.root)['carried']])
        self.assertEqual([('1.1', 'open', True), ('1.2', 'fixed', True), ('1.3', 'refuted', True)],
                         [(u['id'], u['status'], u['stale']) for u in found_used(self.root)])

    def test_a_report_in_another_format_is_refused(self):
        name = self.saved()
        path = self.root / rr.FOLDER / name
        data = json.loads(path.read_text())
        data['schema_version'] = 1
        path.write_text(json.dumps(data))
        self.assertEqual('review_report_unsupported', self.code(rr.show, self.root, name, None))

    def test_render_takes_its_words_from_the_given_texts(self):
        folder = self.root / 'texts'
        (folder / 'plugin').mkdir(parents=True)
        words = {'title': 'T {report} {created}', 'depth': 'D {checked}/{total} {unchecked}', 'none': 'NONE',
                 'status': {s: 'st-' + s for s in rr.STATUSES}, 'class': {'clear': 'c-clear', 'open': 'c-open', 'test': 'c-test'},
                 'managed': 'MANAGED', 'stale': 'STALE', 'expected': 'EXP', 'observed': 'OBS', 'evidence': 'EVI',
                 'proposal': 'PRO', 'test': 'TST', 'reason': 'WHY', 'not_read': 'NR', 'depth_delta': 'DD {base} {full_base} {checked}/{total} {unchecked}',
                 'escalated': 'ESC {reasons}', 'refuted_hidden': 'HIDDEN {count}', 'reasons': {'no_report': 'no report'}}
        (folder / 'plugin/en.json').write_text(json.dumps({'review_report': words}))
        gone = dict(draft()['findings'][0], id='1.2', title='Gone', verdict='refuted', reason='no')
        name = self.saved(findings=[draft()['findings'][0], gone])
        rr.set_status(self.root, name, '1.1', 'confirmed', 'because')
        text = rr.render(self.root, name, Texts(folder), 'en')
        for part in ('D 1/2 R2', 'ESC no report', 'HIDDEN 1', '## G1 First', '### 1.1 A title', '- st-confirmed | c-clear | S | R9', 'EXP: E', 'EVI: `docs/a.md:3`', 'WHY: because', '## NR', '- x.py'):
            self.assertIn(part, text)
        for part in ('STALE', 'Gone', 'st-refuted'):
            self.assertNotIn(part, text)


class WriteTests(Base):
    def test_save_without_the_effective_ignore_rule_writes_nothing(self):
        for text in (None, 'build/\n', '.project/review/\n', '/.project/\n'):
            if text is None:
                (self.root / '.gitignore').unlink()
            else:
                (self.root / '.gitignore').write_text(text)
            self.assertEqual('review_ignore_missing', self.code(rr.save, self.root, draft()))
            self.assertFalse((self.root / '.project').exists())

    def test_save_through_a_link_or_over_a_file_is_refused(self):
        (self.root / 'elsewhere').mkdir()
        (self.root / '.project').symlink_to(self.root / 'elsewhere')
        self.assertEqual('review_link_in_path', self.code(rr.save, self.root, draft()))
        self.assertEqual([], os.listdir(self.root / 'elsewhere'))
        (self.root / '.project').unlink()
        (self.root / '.project').write_text('x')
        self.assertEqual('review_not_a_folder', self.code(rr.save, self.root, draft()))

    def test_two_saves_never_share_a_name_and_foreign_files_are_ignored(self):
        (self.root / rr.FOLDER).mkdir(parents=True)
        (self.root / rr.FOLDER / 'notes.txt').write_text('mine')
        names = {rr.save(self.root, draft())['report'] for _ in range(3)}
        self.assertEqual(3, len(names))
        self.assertEqual(sorted(names), rr.reports(self.root))
        self.assertEqual('mine', (self.root / rr.FOLDER / 'notes.txt').read_text())


class AcrossReportsTests(Base):
    def stored(self, name, identity):
        return next(f for f in rr.load(self.root / rr.FOLDER / name)['findings'] if f['id'] == identity)

    def test_a_second_save_keeps_the_status_of_a_finding_listed_again(self):
        first = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta'), finding('1.3', 'Gamma')]))['report']
        rr.set_status(self.root, first, '1.1', 'confirmed', '')
        rr.set_status(self.root, first, '1.2', 'decided', 'by the person')
        rr.set_status(self.root, first, '1.3', 'refuted', 'wrong')
        again = [finding('1.1', 'alpha', verdict=None), finding('1.2', 'Beta', verdict='confirmed'), finding('1.3', 'Gamma  ', verdict='confirmed', reason='seen again')]
        second = rr.save(self.root, draft(findings=again))['report']
        self.assertEqual(('confirmed', 'confirmed'), tuple(self.stored(second, '1.1')[k] for k in ('status', 'verdict')))
        self.assertEqual(('decided', 'by the person'), tuple(self.stored(second, '1.2')[k] for k in ('status', 'reason')))
        self.assertEqual(('refuted', 'wrong'), tuple(self.stored(second, '1.3')[k] for k in ('status', 'reason')))

    def test_a_fixed_finding_listed_again_is_never_lowered_by_the_verdict_of_the_draft(self):  # R65
        first = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha')]))['report']
        rr.set_status(self.root, first, '1.1', 'confirmed', '')
        rr.set_status(self.root, first, '1.1', 'fixed', 'changed on request')
        second = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha', verdict='confirmed')]))['report']
        self.assertEqual(('fixed', 'changed on request'), tuple(self.stored(second, '1.1')[k] for k in ('status', 'reason')))

    def test_a_confirmed_finding_stays_confirmed_while_its_cited_files_are_unchanged(self):  # R65
        first = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha', verdict='confirmed', reason='seen')]))['report']
        second = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha', verdict='refuted', reason='no')]))['report']
        self.assertEqual(('confirmed', 'confirmed', 'seen'), tuple(self.stored(second, '1.1')[k] for k in ('status', 'verdict', 'reason')))
        self.assertEqual(self.stored(first, '1.1')['updated_at'], self.stored(second, '1.1')['updated_at'])
        (self.root / 'docs/a.md').write_text('changed\n')
        third = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha', verdict='refuted', reason='no')]))['report']
        self.assertEqual('refuted', self.stored(third, '1.1')['status'])

    def test_a_stale_refuted_or_an_open_finding_is_judged_again_by_the_draft(self):
        first = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta')]))['report']
        rr.set_status(self.root, first, '1.1', 'refuted', 'wrong')
        (self.root / 'docs/a.md').write_text('changed\n')
        second = rr.save(self.root, draft(findings=[finding('1.1', 'Alpha', verdict='confirmed'),
                                                   finding('1.2', 'Beta', verdict='refuted', reason='no')]))['report']
        self.assertEqual(['confirmed', 'refuted'], [self.stored(second, i)['status'] for i in ('1.1', '1.2')])

    def test_a_number_of_an_earlier_report_for_another_finding_is_refused_and_nothing_is_written(self):
        self.saved(findings=[finding('1.1', 'Alpha')])
        before = rr.reports(self.root)
        item = finding('1.1', 'Something else')
        self.assertEqual('review_finding_number_taken', self.code(rr.save, self.root, draft(findings=[item])))
        self.assertEqual(before, rr.reports(self.root))
        self.assertEqual('review_finding_number_taken', self.code(rr.check_draft, draft(findings=[finding('2.1', 'New'), item]), self.root))

    def test_a_number_given_up_by_a_later_report_stays_taken(self):
        self.saved(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta')])
        self.saved(findings=[finding('1.1', 'Alpha')])
        self.assertEqual('review_finding_number_taken', self.code(rr.save, self.root, draft(findings=[finding('1.2', 'Other')])))

    def test_an_open_finding_of_an_older_report_is_carried_when_the_newest_report_lacks_it(self):
        first = self.saved(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta', verdict='confirmed')])
        second = self.saved(groups=[{'id': 'G1', 'title': 'First'}, {'id': 'G2', 'title': 'Second'}],
                            findings=[finding('2.1', 'Gamma', group='G2')])
        found = rr.carried(self.root)
        self.assertEqual(second, found['report'])
        self.assertEqual([('1.1', first), ('1.2', first), ('2.1', second)], [(f['id'], f['report']) for f in found['carried']])
        self.assertEqual(['1.1', '1.2', '2.1'], [u['id'] for u in found['used']])

    def test_the_newest_state_of_a_number_wins_in_carried_and_refuted(self):
        first = self.saved(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta', verdict='refuted', reason='no')])
        (self.root / 'docs/a.md').write_text('changed\n')
        second = self.saved(findings=[finding('1.1', 'Alpha', verdict='refuted', reason='no'), finding('1.2', 'Beta', verdict='confirmed')])
        self.assertEqual([('1.2', second)], [(f['id'], f['report']) for f in rr.carried(self.root)['carried']])
        self.assertEqual([('1.1', second)], [(f['id'], f['report']) for f in rr.refuted(self.root)['refuted']])
        self.assertLess(first, second)

    def test_decided_fixed_and_refuted_findings_of_older_reports_are_not_carried(self):
        first = self.saved(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta', verdict='confirmed'),
                                     finding('1.3', 'Gamma', verdict='refuted', reason='no'), finding('1.4', 'Delta')])
        rr.set_status(self.root, first, '1.1', 'decided', 'chosen')
        rr.set_status(self.root, first, '1.2', 'fixed', 'done')
        self.saved(findings=[finding('2.1', 'Epsilon')])
        self.assertEqual(['1.4', '2.1'], [f['id'] for f in rr.carried(self.root)['carried']])
        self.assertEqual(['decided', 'fixed', 'refuted', 'open', 'open'], [u['status'] for u in rr.carried(self.root)['used']])

    def test_set_status_without_a_report_changes_the_newest_report_that_holds_the_finding(self):
        first = self.saved(findings=[finding('1.1', 'Alpha'), finding('1.2', 'Beta')])
        second = self.saved(findings=[finding('2.1', 'Gamma')])
        self.assertEqual(first, rr.set_status(self.root, None, '1.2', 'confirmed', '')['report'])
        self.assertEqual(second, rr.set_status(self.root, None, '2.1', 'confirmed', '')['report'])
        self.assertEqual('review_finding_unknown', self.code(rr.set_status, self.root, None, '9.9', 'confirmed', ''))
        self.assertEqual(['2.1'], [f['id'] for f in rr.carried(self.root)['carried'] if f['status'] == 'confirmed' and f['report'] == second])


def delta_draft(**changes):
    mode = {'commit': 'a' * 40, 'mode': 'delta', 'base': 'a' * 40, 'full_base': 'b' * 40, 'escalation': [],
            'delta': {'files': ['docs/a.md'], 'requirements': ['R9'], 'standards_only': [], 'hashes': {'docs/a.md': 'c' * 64}},
            'completeness': {'checked': 1, 'total': 1, 'unchecked': []}}
    mode.update(changes)
    return draft(**mode)


class ModeTests(Base):
    """R66: what a report covers is stored with it, and only the current format is read."""

    def test_a_report_of_the_changes_is_stored_with_its_base_and_its_changed_set(self):
        name = self.saved(**{k: v for k, v in delta_draft().items() if k in ('commit', 'mode', 'base', 'full_base', 'delta', 'escalation', 'completeness')})
        shown = rr.show(self.root, name, None)
        self.assertEqual(('delta', 'a' * 40, 'b' * 40, ['docs/a.md'], []), (shown['mode'], shown['base'], shown['full_base'],
                                                                        shown['delta']['files'], shown['escalation']))
        self.assertEqual({'docs/a.md': 'c' * 64}, shown['delta']['hashes'])

    def test_a_full_report_has_no_base_no_delta_and_is_its_own_full_base(self):
        ok = self.saved(commit='d' * 40, full_base='d' * 40)
        self.assertEqual(('full', None, 'd' * 40, None), tuple(rr.show(self.root, ok, None)[k] for k in ('mode', 'base', 'full_base', 'delta')))
        for changes in ({'base': 'a' * 40}, {'delta': delta_draft()['delta']}, {'full_base': 'e' * 40}, {'full_base': None}, {'escalation': 'no_report'}, {'escalation': ['']}):
            self.assertEqual('review_report_incomplete', self.code(rr.check_draft, draft(**dict({'commit': 'd' * 40, 'full_base': 'd' * 40}, **changes)), self.root), changes)

    def test_a_full_draft_without_the_keys_base_delta_or_full_base_is_incomplete_not_a_crash_and_writes_nothing(self):  # R65
        for key in ('base', 'delta', 'full_base', 'escalation'):
            whole = draft(commit='d' * 40, full_base='d' * 40)
            del whole[key]
            with self.subTest(key=key):
                self.assertEqual('review_report_incomplete', self.code(rr.check_draft, whole, self.root))
                self.assertEqual('review_report_incomplete', self.code(rr.save, self.root, whole))
                self.assertEqual([], rr.reports(self.root))

    def test_a_report_of_the_changes_needs_every_part_and_names_no_reason_for_a_full_check(self):
        self.assertEqual('delta', rr.check_draft(delta_draft(), self.root)['mode'])
        broken = [{'base': None}, {'full_base': None}, {'commit': None}, {'escalation': ['no_report']}, {'delta': None}, {'mode': 'other'},
                  {'delta': dict(delta_draft()['delta'], files='docs/a.md')}, {'delta': {k: v for k, v in delta_draft()['delta'].items() if k != 'hashes'}},
                  {'delta': dict(delta_draft()['delta'], hashes={'docs/a.md': 'xyz'})}, {'delta': dict(delta_draft()['delta'], extra=[])}]
        for changes in broken:
            self.assertEqual('review_report_incomplete', self.code(rr.check_draft, delta_draft(**changes), self.root), changes)

    def test_the_counts_of_a_report_agree_with_each_other_and_with_the_changed_set(self):  # R62, R66
        broken = [{'completeness': {'checked': 1, 'total': 2, 'unchecked': []}},  # one is unchecked but none is named
                  {'completeness': {'checked': 0, 'total': 1, 'unchecked': ['R9', 'R8']}},
                  {'completeness': {'checked': 2, 'total': 2, 'unchecked': []}}]  # the changed set holds one requirement, not two
        for changes in broken:
            self.assertEqual('review_report_incomplete', self.code(rr.check_draft, delta_draft(**changes), self.root), changes)
        self.assertEqual('review_report_incomplete', self.code(rr.check_draft, draft(completeness={'checked': 1, 'total': 3, 'unchecked': ['R2']}), self.root))
        self.assertEqual([], rr.check_draft(delta_draft(completeness={'checked': 0, 'total': 1, 'unchecked': ['R9']}), self.root)['completeness']['unchecked'][1:])

    def test_a_report_of_the_format_before_is_refused_with_its_path_and_never_changed_or_overwritten(self):
        folder = self.root / rr.FOLDER
        folder.mkdir(parents=True)
        old = folder / '20260101T000000Z.json'
        old.write_text(json.dumps({'schema_version': 1, 'findings': [], 'groups': [], 'commit': None}))
        before = old.read_bytes()
        for call in (lambda: rr.save(self.root, draft()), lambda: rr.show(self.root, None, None), lambda: rr.carried(self.root), lambda: rr.refuted(self.root)):
            with self.assertRaises(Failure) as caught:
                call()
            self.assertEqual(('review_report_unsupported', str(old)), (caught.exception.code, str(caught.exception.facts['path'])))
        self.assertEqual(before, old.read_bytes())
        self.assertEqual([old.name], sorted(os.listdir(folder)))

    def test_render_words_a_check_of_the_changes_and_a_forced_full_check_and_never_says_complete(self):
        texts = Texts(ROOT / 'skills/_shared/messages')
        name = self.saved(**{k: v for k, v in delta_draft().items() if k in ('commit', 'mode', 'base', 'full_base', 'delta', 'escalation', 'completeness')})
        view = rr.render(self.root, name, texts, 'en')
        self.assertIn('Check of the changes since ' + 'a' * 40 + ' (the last full check was at ' + 'b' * 40 + ')', view)
        self.assertIn('This is not a complete review.', view)
        full = self.saved(commit='d' * 40, full_base='d' * 40, escalation=['standards_changed', 'full_requested'])
        german = rr.render(self.root, full, texts, 'de')
        self.assertIn('Das ganze Repository wurde geprüft, weil: sich ein Standard geändert hat, eine vollständige Prüfung gewünscht war.', german)

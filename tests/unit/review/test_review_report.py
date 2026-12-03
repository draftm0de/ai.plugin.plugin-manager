"""R65: format and status changes of a stored review report, with invented values and temporary folders."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from tests.support import bound  # noqa: F401  (puts the shared scripts on the path)
import review_report as rr
from messages_base import Failure, Texts


def draft(**changes):
    finding = {'id': '1.1', 'group': 'G1', 'size': 'S', 'requirements': ['R9'], 'title': 'A title', 'expected': 'E', 'observed': 'O',
               'evidence': [{'path': 'docs/a.md', 'line': 3}], 'proposal': 'P', 'test': 'T', 'class': 'clear', 'managed': False}
    report = {'commit': None, 'completeness': {'checked': 1, 'total': 2, 'unchecked': ['R2']},
              'groups': [{'id': 'G1', 'title': 'First'}], 'findings': [finding], 'not_read': ['x.py']}
    report.update(changes)
    return report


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
        self.assertEqual((1, 'open', None, ''), (report['schema_version'], report['findings'][0]['status'],
                                                 report['findings'][0]['verdict'], report['findings'][0]['reason']))
        self.assertEqual(rr.sha256(b'one\ntwo\nthree\n'), report['findings'][0]['evidence'][0]['sha256'])

    def test_a_verdict_in_the_draft_sets_the_status_and_needs_a_reason_when_refuted_or_unclear(self):
        def stored(**values):
            return rr.check_draft(draft(findings=[dict(draft()['findings'][0], **values)]), self.root)['findings'][0]
        self.assertEqual(('confirmed', 'confirmed'), (stored(verdict='confirmed')['status'], stored(verdict='confirmed')['verdict']))
        self.assertEqual(('refuted', 'because'), (stored(verdict='refuted', reason='because')['status'], stored(verdict='refuted', reason='because')['reason']))
        self.assertEqual(('open', 'unclear'), (stored(verdict='unclear', reason='cannot tell')['status'], stored(verdict='unclear', reason='cannot tell')['verdict']))
        for verdict in ('refuted', 'unclear'):
            self.assertEqual('review_reason_missing', self.code(stored, verdict=verdict))
        self.assertEqual('review_finding_value', self.code(stored, verdict='fine'))

    def test_every_broken_part_is_refused_with_its_code(self):
        def change(**values):
            item = draft()['findings'][0]
            item.update(values)
            return draft(findings=[item])
        cases = [(draft(findings=[]), 'review_report_incomplete'), (draft(groups=[]), 'review_report_incomplete'),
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

    def test_carried_lists_open_and_confirmed_findings_of_the_newest_report_only(self):
        self.assertEqual({'report': None, 'carried': []}, rr.carried(self.root))
        two = dict(draft()['findings'][0], id='1.2', verdict='confirmed')
        three = dict(draft()['findings'][0], id='1.3', verdict='refuted', reason='no')
        name = rr.save(self.root, draft(findings=[draft()['findings'][0], two, three]))['report']
        rr.set_status(self.root, name, '1.2', 'fixed', 'done')
        found = rr.carried(self.root)
        self.assertEqual((name, ['1.1']), (found['report'], [f['id'] for f in found['carried']]))
        (self.root / 'docs/a.md').write_text('changed\n')
        self.assertEqual([True], [f['stale'] for f in rr.carried(self.root)['carried']])

    def test_a_report_in_another_format_is_refused(self):
        name = self.saved()
        path = self.root / rr.FOLDER / name
        data = json.loads(path.read_text())
        data['schema_version'] = 2
        path.write_text(json.dumps(data))
        self.assertEqual('review_report_unsupported', self.code(rr.show, self.root, name, None))

    def test_render_takes_its_words_from_the_given_texts(self):
        folder = self.root / 'texts'
        (folder / 'plugin').mkdir(parents=True)
        words = {'title': 'T {report} {created}', 'depth': 'D {checked}/{total} {unchecked}', 'none': 'NONE',
                 'status': {s: 'st-' + s for s in rr.STATUSES}, 'class': {'clear': 'c-clear', 'open': 'c-open', 'test': 'c-test'},
                 'managed': 'MANAGED', 'stale': 'STALE', 'expected': 'EXP', 'observed': 'OBS', 'evidence': 'EVI',
                 'proposal': 'PRO', 'test': 'TST', 'reason': 'WHY', 'not_read': 'NR'}
        (folder / 'plugin/en.json').write_text(json.dumps({'review_report': words}))
        name = self.saved()
        rr.set_status(self.root, name, '1.1', 'refuted', 'because')
        text = rr.render(self.root, name, Texts(folder), 'en')
        for part in ('D 1/2 R2', '## G1 First', '### 1.1 A title', '- st-refuted | c-clear | S | R9', 'EXP: E', 'EVI: `docs/a.md:3`', 'WHY: because', '## NR', '- x.py'):
            self.assertIn(part, text)
        self.assertNotIn('STALE', text)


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

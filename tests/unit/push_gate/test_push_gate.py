"""R67: the functions of the gate of the pre-push hook with invented values; Git is replaced where a function asks it."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
SPEC = importlib.util.spec_from_file_location('push_gate_under_test', ROOT / 'scripts/push_gate.py')
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
A, B, ZERO = 'a' * 40, 'b' * 40, '0' * 40


def report(commit, mode='full', base=None, full_base=None, files=(), hashes=None, findings=()):
    return {'schema_version': 2, 'commit': commit, 'mode': mode, 'base': base, 'full_base': full_base or commit,
            'delta': None if mode == 'full' else {'files': list(files), 'hashes': hashes or {}, 'requirements': [], 'standards_only': []},
            'findings': list(findings)}


def finding(identity, status, *paths):
    return {'id': identity, 'status': status, 'evidence': [{'path': path, 'line': 1, 'sha256': 'x'} for path in paths]}


class ParseTests(unittest.TestCase):
    def test_the_lines_of_the_hook_give_local_and_remote_state_and_a_deletion_is_skipped(self):
        lines = ['refs/heads/main %s refs/heads/main %s' % (A, B), 'refs/heads/gone %s refs/heads/gone %s' % (ZERO, B), '']
        self.assertEqual([(A, B)], gate.parse_refs(lines))

    def test_a_malformed_line_is_a_coded_failure(self):
        for line in ('nonsense', 'refs/heads/main %s refs/heads/main' % A, 'refs/heads/main xyz refs/heads/main %s' % B):
            with self.subTest(line=line):
                with self.assertRaises(gate.messages_base.Failure) as caught:
                    gate.parse_refs([line])
                self.assertEqual('PUSH_INPUT_INVALID', caught.exception.code)


class ChainTests(unittest.TestCase):
    def reports(self, *items):
        return [('%02d.json' % number, item) for number, item in enumerate(items)]

    def test_a_chain_of_changes_ends_in_the_full_report_it_names(self):
        reports = self.reports(report('f1'), report('c1', 'delta', 'f1', 'f1'), report('c2', 'delta', 'c1', 'f1'))
        self.assertTrue(gate.chain_valid(None, reports, 2))
        self.assertTrue(gate.chain_valid(None, reports, 1))
        self.assertTrue(gate.chain_valid(None, reports, 0))

    def test_a_chain_with_a_missing_member_or_another_full_base_is_broken(self):
        missing = self.reports(report('f1'), report('c2', 'delta', 'c1', 'f1'))
        self.assertFalse(gate.chain_valid(None, missing, 1))
        other = self.reports(report('f1'), report('c1', 'delta', 'f1', 'f2'))
        self.assertFalse(gate.chain_valid(None, other, 1))
        mixed = self.reports(report('f1'), report('c1', 'delta', 'f1', 'f1'), report('c2', 'delta', 'c1', 'f9'))
        self.assertFalse(gate.chain_valid(None, mixed, 2))

    def test_a_report_never_rests_on_a_newer_one_or_on_itself(self):
        newer = [('01.json', report('c1', 'delta', 'c2', 'f1')), ('02.json', report('c2', 'delta', 'c1', 'f1')), ('00.json', report('f1'))]
        self.assertFalse(gate.chain_valid(None, newer, 0))
        self.assertFalse(gate.chain_valid(None, self.reports(report('c1', 'delta', 'c1', 'c1')), 0))


class DeltaContentTests(unittest.TestCase):
    def test_the_changed_files_must_have_the_content_that_was_reviewed(self):
        with tempfile.TemporaryDirectory() as box:
            (Path(box) / 'a.txt').write_bytes(b'one')
            good = hashlib.sha256(b'one').hexdigest()
            self.assertTrue(gate.delta_matches(report('c', 'delta', 'f', 'f', ['a.txt'], {'a.txt': good}), box))
            self.assertFalse(gate.delta_matches(report('c', 'delta', 'f', 'f', ['a.txt'], {'a.txt': 'f' * 64}), box))
            self.assertFalse(gate.delta_matches(report('c', 'delta', 'f', 'f', ['a.txt'], {}), box))  # reviewed as absent, pushed present
            self.assertTrue(gate.delta_matches(report('c', 'delta', 'f', 'f', ['gone.txt'], {}), box))  # absent on both sides
            self.assertFalse(gate.delta_matches({'delta': None}, box))


class CoveringTests(unittest.TestCase):
    def trees(self, mapping):
        return mock.patch.object(gate, 'tree_of', lambda ctx, commit: mapping.get(commit))

    def test_a_full_report_of_the_same_tree_covers_even_when_the_commit_differs(self):
        with self.trees({'new': 't1', 'old': 't1'}):
            self.assertIsNotNone(gate.covering(None, [('1.json', report('old'))], 'new', '.'))

    def test_a_report_of_another_tree_covers_nothing(self):
        with self.trees({'new': 't2', 'old': 't1'}):
            self.assertIsNone(gate.covering(None, [('1.json', report('old'))], 'new', '.'))

    def test_a_report_of_the_changes_needs_its_chain(self):
        with tempfile.TemporaryDirectory() as box, self.trees({'new': 't2', 'c1': 't2', 'f1': 't1'}):
            full = ('1.json', report('f1'))
            part = ('2.json', report('c1', 'delta', 'f1', 'f1'))
            self.assertEqual('2.json', gate.covering(None, [full, part], 'new', box)[0])
            self.assertIsNone(gate.covering(None, [part], 'new', box))

    def test_an_unknown_pushed_tree_covers_nothing(self):
        with self.trees({}):
            self.assertIsNone(gate.covering(None, [('1.json', report('old'))], 'new', '.'))


class FindingTests(unittest.TestCase):
    def test_the_newest_report_decides_the_state_of_a_number(self):
        reports = [('1.json', {'findings': [finding('1.1', 'confirmed', 'a.py')]}), ('2.json', {'findings': [finding('1.1', 'fixed', 'a.py')]})]
        self.assertEqual([], gate.findings_of(reports, {'a.py'}, 'confirmed'))

    def test_only_findings_of_pushed_files_count_and_one_without_a_file_always_does(self):
        reports = [('1.json', {'findings': [finding('1.1', 'confirmed', 'a.py'), finding('1.2', 'confirmed', 'b.py'), finding('1.10', 'confirmed'),
                                            finding('1.3', 'open', 'a.py')]})]
        self.assertEqual(['1.1', '1.10'], gate.findings_of(reports, {'a.py'}, 'confirmed'))
        self.assertEqual(['1.3'], gate.findings_of(reports, {'a.py'}, 'open'))

    def test_findings_are_sorted_by_number_not_by_text(self):
        reports = [('1.json', {'findings': [finding('2.10', 'confirmed'), finding('2.9', 'confirmed'), finding('10.1', 'confirmed')]})]
        self.assertEqual(['2.9', '2.10', '10.1'], gate.findings_of(reports, set(), 'confirmed'))


class ExportTests(unittest.TestCase):
    def test_only_plain_files_and_folders_inside_the_folder_are_exported(self):
        import tarfile
        names = {'ok/a.txt': tarfile.REGTYPE, '/abs.txt': tarfile.REGTYPE, '../up.txt': tarfile.REGTYPE, 'link': tarfile.SYMTYPE, 'dir': tarfile.DIRTYPE}
        found = {}
        for name, kind in names.items():
            member = tarfile.TarInfo(name)
            member.type = kind
            found[name] = gate.safe_member(member)
        self.assertEqual({'ok/a.txt': True, '/abs.txt': False, '../up.txt': False, 'link': False, 'dir': True}, found)


class ExportAttributeTests(unittest.TestCase):
    def test_the_export_attributes_are_found_in_every_form(self):
        for text in ('*.md export-ignore', 'docs/** -export-ignore', 'a.txt text export-subst', '"a b.txt" export-subst', '*.py export-ignore=1',
                     '[attr]hide export-ignore', '# c\n\n*.x eol=lf\n/dir export-ignore'):
            with self.subTest(text=text):
                self.assertTrue(gate.has_export_attribute(text))

    def test_other_attributes_comments_and_a_pattern_with_the_name_are_not_found(self):
        for text in ('', '# export-ignore', '* -text', '*.txt eol=lf linguist-generated', 'export-ignore', '"export-ignore" text'):
            with self.subTest(text=text):
                self.assertFalse(gate.has_export_attribute(text))


class NoticeTests(unittest.TestCase):
    def test_the_notice_comes_from_the_base_texts_in_the_language(self):
        texts = gate.messages_base.Texts(ROOT / 'skills/_shared/messages')
        context = gate.Context(ROOT, texts, 'demo')
        self.assertEqual('The stored review has open findings in files of this push: 1.2, 3.1. They do not stop the push.',
                         gate.notice(context, 'en', 'push_open', findings='1.2, 3.1'))
        self.assertIn('Befunde', gate.notice(context, 'de-AT', 'push_open', findings='1.2'))


if __name__ == '__main__':
    unittest.main()

"""R66: the set of a check of the changes, derived from real temporary Git repositories with invented content."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
SCRIPT = ROOT / 'skills/_shared/scripts/review_delta.py'
ENV = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.test', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.test',
           GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
SCOPE = """# Scope

## R1: First

Status: confirmed
Acceptance: first
Source: src/a.py
Test: tests/test_a.py

## R2: Second

Status: confirmed
Acceptance: second
Source: src/b.py
"""
MESSAGES = {'review_report': {'title': 'T'}, 'failures': {'review_x': {'cause': 'c'}, 'other': {'cause': 'o'}}}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.root = Path(box.name) / 'repo'
        self.root.mkdir()
        self.write('SCOPE.md', SCOPE)
        self.write('src/a.py', 'a\n')
        self.write('src/b.py', 'b\n')
        self.write('tests/test_a.py', 't\n')
        self.write('notes/free.md', 'free\n')
        self.write('.gitignore', '/.project/review/\n')
        self.git('init', '-q')
        self.commit('first')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True, check=True, env=ENV).stdout.strip()

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)
        return self.git('rev-parse', 'HEAD')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def report(self, name='20260101T000000Z.json', **changes):
        head = self.git('rev-parse', 'HEAD')
        data = {'schema_version': 2, 'created_at': '2026-01-01T00:00:00Z', 'commit': head, 'mode': 'full', 'base': None, 'full_base': head,
                'delta': None, 'escalation': [], 'completeness': {'checked': 1, 'total': 1, 'unchecked': []},
                'groups': [{'id': 'G1', 'title': 'First'}], 'findings': [], 'not_read': []}
        data.update(changes)
        folder = self.root / '.project/review'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(json.dumps(data))
        return head

    def call(self, *extra, target=None):
        run = subprocess.run([sys.executable, '-B', str(SCRIPT), 'delta', '--target', str(target or self.root), *extra], capture_output=True, text=True,
                             cwd=self.root.parent, env=ENV)
        return run.returncode, (json.loads(run.stdout) if run.stdout else None), run.stderr


class FullChecksTests(Base):
    def test_a_folder_without_git_is_checked_in_full(self):
        plain = self.root.parent / 'plain'
        plain.mkdir()
        code, out, _ = self.call(target=plain)
        self.assertEqual((0, 'full', None, None, ['no_git']), (code, out['mode'], out['head'], out['delta'], out['escalation']))

    def test_without_a_stored_report_everything_is_checked_and_a_wish_for_everything_comes_first(self):
        head = self.git('rev-parse', 'HEAD')
        _, out, _ = self.call()
        self.assertEqual(('full', head, None, head, None, ['no_report']), (out['mode'], out['head'], out['base'], out['full_base'], out['delta'], out['escalation']))
        _, out, _ = self.call('--full')
        self.assertEqual(['full_requested', 'no_report'], out['escalation'])

    def test_a_report_without_a_usable_base_state_gives_a_full_check(self):
        for changes, reason in (({'commit': None}, 'base_missing'), ({'full_base': None}, 'base_missing'), ({'commit': '0' * 40}, 'base_unreachable'),
                                ({'full_base': '1' * 40}, 'base_unreachable')):
            self.report(**changes)
            _, out, _ = self.call()
            self.assertEqual(('full', [reason]), (out['mode'], out['escalation']), changes)

    def test_each_change_of_the_measure_gives_a_full_check_with_its_reason(self):
        for name, text, reason in (('docs/standards/coding.md', 'x\n', 'standards_changed'), ('AGENTS.md', 'x\n', 'agents_changed'),
                                   ('skills/review/SKILL.md', 'x\n', 'review_rules_changed'),
                                   ('skills/_shared/references/scope-review.md', 'x\n', 'review_rules_changed'),
                                   ('skills/_shared/scripts/review_delta.py', 'x\n', 'review_rules_changed'),
                                   ('skills/_shared/templates/plugin/sync/Makefile', 'x\n', 'managed_changed')):
            self.write(name, text)
            self.commit('base ' + name)
            self.report()
            self.write(name, 'y\n')
            _, out, _ = self.call()
            self.assertEqual(('full', [reason]), (out['mode'], out['escalation']), name)
            self.git('checkout', '-q', '--', name)

    def test_a_file_the_lock_records_is_a_synced_file(self):
        self.write('.project/plugins/plugin-manager/skeleton.json', json.dumps({'schema_version': 2, 'files': {'Makefile': {}}}))
        self.write('Makefile', 'one\n')
        self.git('add', '-f', '.project/plugins/plugin-manager/skeleton.json')
        self.commit('lock')
        self.report()
        self.write('Makefile', 'two\n')
        self.write('src/a.py', 'changed\n')
        _, out, _ = self.call()
        self.assertEqual(('full', ['managed_changed']), (out['mode'], out['escalation']))

    def test_only_the_review_words_of_a_message_file_make_a_full_check(self):
        name = 'skills/_shared/messages/plugin/en.json'
        self.write(name, json.dumps(MESSAGES))
        self.commit('messages')
        self.report()
        other = json.loads(json.dumps(MESSAGES))
        other['failures']['other'] = {'cause': 'changed'}
        self.write(name, json.dumps(other))
        _, out, _ = self.call()
        self.assertEqual(('delta', []), (out['mode'], out['escalation']))
        other['failures']['review_x'] = {'cause': 'changed'}
        self.write(name, json.dumps(other))
        _, out, _ = self.call()
        self.assertEqual(('full', ['review_rules_changed']), (out['mode'], out['escalation']))


class ChangedSetTests(Base):
    def test_a_changed_file_brings_the_requirements_that_name_it_and_leaves_the_others_out(self):
        head = self.report()
        self.write('src/a.py', 'changed\n')
        self.write('notes/free.md', 'changed\n')
        code, out, err = self.call()
        self.assertEqual((0, ''), (code, err))
        self.assertEqual(('delta', head, head, head, []), (out['mode'], out['head'], out['base'], out['full_base'], out['escalation']))
        self.assertEqual((['notes/free.md', 'src/a.py', 'tests/test_a.py'], ['R1'], ['notes/free.md']),  # the test file R1 names joins the set
                         (out['delta']['files'], out['delta']['requirements'], out['delta']['standards_only']))
        self.assertEqual({'notes/free.md': digest('changed\n'), 'src/a.py': digest('changed\n'), 'tests/test_a.py': digest('t\n')},
                         out['delta']['hashes'])

    def test_a_test_file_counts_like_a_source_file_and_nothing_changed_gives_an_empty_set(self):
        self.report()
        _, out, _ = self.call()
        self.assertEqual({'files': [], 'requirements': [], 'standards_only': [], 'hashes': {}}, out['delta'])
        self.write('tests/test_a.py', 'changed\n')
        _, out, _ = self.call()
        self.assertEqual((['src/a.py', 'tests/test_a.py'], ['R1'], []),  # the source file R1 names joins the set
                         (out['delta']['files'], out['delta']['requirements'], out['delta']['standards_only']))

    def test_the_files_an_included_requirement_names_join_the_set_only_when_they_exist(self):  # R66
        self.report()
        self.write('SCOPE.md', SCOPE.replace('Source: src/b.py', 'Source: src/b.py\nSource: src/missing.py\nSource: .idea/x.xml'))
        self.write('.idea/x.xml', 'x')
        _, out, _ = self.call()
        self.assertEqual(['R2'], out['delta']['requirements'])
        self.assertEqual(['SCOPE.md', 'src/b.py'], out['delta']['files'])

    def test_committed_untracked_and_uncommitted_changes_all_count_and_private_places_do_not(self):
        self.report()
        self.write('src/a.py', 'committed\n')
        self.commit('later')
        self.write('src/b.py', 'uncommitted\n')
        self.write('src/new.py', 'untracked\n')
        self.write('.project/review/foreign.json', '{}')
        self.write('.idea/x.xml', 'x')
        _, out, _ = self.call()
        self.assertEqual(['src/a.py', 'src/b.py', 'src/new.py', 'tests/test_a.py'], out['delta']['files'])
        self.assertEqual(['R1', 'R2'], out['delta']['requirements'])
        self.assertEqual(['src/new.py'], out['delta']['standards_only'])

    def test_a_rename_counts_both_paths_and_a_removed_file_has_no_hash(self):
        self.report()
        self.git('mv', 'src/a.py', 'src/c.py')
        (self.root / 'src/b.py').unlink()
        _, out, _ = self.call()
        self.assertEqual(['src/a.py', 'src/b.py', 'src/c.py', 'tests/test_a.py'], out['delta']['files'])
        self.assertEqual(['src/c.py', 'tests/test_a.py'], list(out['delta']['hashes']))
        self.assertEqual(['R1', 'R2'], out['delta']['requirements'])

    def test_a_changed_requirement_is_in_the_set_without_any_changed_source_and_scope_is_never_standards_only(self):
        self.report()
        self.write('SCOPE.md', SCOPE.replace('Acceptance: second', 'Acceptance: second, now different'))
        _, out, _ = self.call()
        self.assertEqual((['SCOPE.md', 'src/b.py'], ['R2'], []),
                         (out['delta']['files'], out['delta']['requirements'], out['delta']['standards_only']))
        self.write('SCOPE.md', SCOPE + '\n## R3: Third\n\nStatus: draft\nAcceptance: third\nSource: src/c.py\n')
        _, out, _ = self.call()
        self.assertEqual(['R3'], out['delta']['requirements'])

    def test_a_requirement_removed_since_the_base_is_in_the_set(self):
        self.report()
        self.write('SCOPE.md', SCOPE.split('## R2')[0])
        _, out, _ = self.call()
        self.assertEqual(['R2'], out['delta']['requirements'])

    def test_a_stale_finding_brings_its_files_and_requirements_although_nothing_changed_since_the_base(self):
        finding = {'id': '1.1', 'group': 'G1', 'size': 'S', 'requirements': ['R2'], 'title': 'Old', 'expected': 'e', 'observed': 'o',
                   'evidence': [{'path': 'src/b.py', 'line': 1, 'sha256': '0' * 64}], 'proposal': 'p', 'test': 't', 'class': 'clear',
                   'managed': False, 'status': 'confirmed', 'verdict': 'confirmed', 'reason': '', 'updated_at': '2026-01-01T00:00:00Z'}
        self.report(findings=[finding])
        _, out, _ = self.call()
        self.assertEqual((['src/b.py'], ['R2']), (out['delta']['files'], out['delta']['requirements']))

    def refuted(self, path, sha256):
        return {'id': '1.1', 'group': 'G1', 'size': 'S', 'requirements': ['R2'], 'title': 'Old', 'expected': 'e', 'observed': 'o',
                'evidence': [{'path': path, 'line': 1, 'sha256': sha256}], 'proposal': 'p', 'test': 't', 'class': 'clear',
                'managed': False, 'status': 'refuted', 'verdict': 'refuted', 'reason': 'not a defect', 'updated_at': '2026-01-01T00:00:00Z'}

    def test_the_file_of_a_refuted_finding_that_became_stale_by_a_change_since_the_base_is_in_the_set(self):  # R66, review finding 7.6
        self.write('src/b.py', 'b\n')
        self.report(findings=[self.refuted('src/b.py', digest('b\n'))])
        self.write('src/b.py', 'changed\n')  # the cited file changes after the report: stale, and a change since the base
        _, out, _ = self.call()
        self.assertEqual((['src/b.py'], ['R2']), (out['delta']['files'], out['delta']['requirements']))

    def test_the_file_of_a_refuted_finding_that_is_stale_without_a_change_since_the_base_is_in_the_set(self):  # R66, review finding 7.6
        self.report(findings=[self.refuted('src/b.py', digest('state at the time of the report\n'))])  # reset or changed before the base
        _, out, _ = self.call()
        self.assertEqual((['src/b.py'], ['R2']), (out['delta']['files'], out['delta']['requirements']))

    def test_the_file_of_a_refuted_finding_with_an_unchanged_file_is_not_in_the_set(self):
        self.report(findings=[self.refuted('src/b.py', digest('b\n'))])
        _, out, _ = self.call()
        self.assertEqual(([], []), (out['delta']['files'], out['delta']['requirements']))


class CommandLineTests(Base):
    def test_the_call_writes_nothing(self):
        self.report()
        self.write('src/a.py', 'changed\n')
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file() and '.git' not in p.parts}
        self.call()
        self.call('--full')
        after = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file() and '.git' not in p.parts}
        self.assertEqual(before, after)

    def test_a_report_of_the_format_before_stops_the_call_with_its_path(self):
        folder = self.root / '.project/review'
        folder.mkdir(parents=True)
        (folder / '20260101T000000Z.json').write_text(json.dumps({'schema_version': 1, 'findings': [], 'groups': []}))
        code, out, err = self.call()
        self.assertEqual((1, None), (code, out))
        self.assertIn(str(folder / '20260101T000000Z.json'), err)
        self.assertIn('could not be completed, because', err)

    def test_a_target_that_is_no_folder_is_refused_with_its_message_in_both_languages(self):
        missing = self.root / 'nothing'
        code, out, err = self.call(target=missing)
        self.assertEqual((1, None), (code, out))
        self.assertIn(str(missing) + ' is not a folder', err)
        code, _, err = self.call('--message-language', 'de', target=missing)
        self.assertIn(str(missing) + ' kein Ordner ist', err)

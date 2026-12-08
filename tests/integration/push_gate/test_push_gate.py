"""R67: the pre-push hook in real temporary Git repositories: the real hook and gate, real Git, invented reports and checks."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
TEMPLATE = ROOT / 'skills/_shared/templates/plugin/sync'
ENV = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.test', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.test',
           GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
ZERO = '0' * 40
# A check of the invented plugin: fails when the exported state holds a file BAD, and must not be run on the working copy.
CHECK = """import sys
from pathlib import Path
source = Path(sys.argv[sys.argv.index('--source') + 1])
sys.exit(1 if (source / 'BAD').exists() or (source / '.git').exists() else 0)
"""
PLUGIN_CHECK = "import sys\nsys.exit(0)\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Repository(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.box = Path(box.name).resolve()
        self.repo = self.box / 'plugin'
        self.remote = self.box / 'origin.git'
        self.git(self.box, 'init', '--bare', '-q', str(self.remote))
        self.repo.mkdir()
        self.git(self.repo, 'init', '-q', '-b', 'main')
        self.git(self.repo, 'remote', 'add', 'origin', str(self.remote))
        self.write('plugin.json', json.dumps({'name': 'demo'}))
        self.write('.gitignore', '/.project/review/\n')
        for name in ('structure', 'standards', 'conventions', 'docs', 'hashes'):
            self.write('scripts/verify/%s.py' % name, CHECK)
        self.write('scripts/plugin.py', PLUGIN_CHECK)
        shutil.copy2(TEMPLATE / 'scripts/push_gate.py', self.repo / 'scripts/push_gate.py')
        (self.repo / 'githooks').mkdir()
        shutil.copy2(TEMPLATE / 'githooks/pre-push', self.repo / 'githooks/pre-push')
        for relative in ('scripts/messages_base.py', 'scripts/operator_language.py', 'messages/base/de.json', 'messages/base/en.json', 'messages/base/neutral.json'):
            target = self.repo / 'skills/_shared' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEMPLATE / 'skills/_shared' / relative, target)
        self.write('old.txt', 'old')
        self.first = self.commit('first')
        self.git(self.repo, 'push', '-q', 'origin', 'main')

    def git(self, folder, *args):
        done = subprocess.run(['git', *args], cwd=folder, env=ENV, capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        return done.stdout.strip()

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def commit(self, message):
        self.git(self.repo, 'add', '-A')
        self.git(self.repo, 'commit', '-q', '-m', message)
        return self.git(self.repo, 'rev-parse', 'HEAD')

    def report(self, name, commit, mode='full', base=None, full_base=None, files=(), findings=(), **extra):
        hashes = {file: sha((self.repo / file).read_bytes()) for file in files if (self.repo / file).is_file()}
        data = {'schema_version': 2, 'created_at': name, 'commit': commit, 'mode': mode, 'base': base, 'full_base': full_base or commit,
                'delta': None if mode == 'full' else {'files': list(files), 'requirements': [], 'standards_only': [], 'hashes': hashes},
                'escalation': [], 'completeness': {'checked': 1, 'total': 1, 'unchecked': []}, 'groups': [{'id': 'G1', 'title': 'g'}],
                'findings': list(findings), 'not_read': []}
        data.update(extra)
        folder = self.repo / '.project/review'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (name + '.json')).write_text(json.dumps(data), encoding='utf-8')

    def finding(self, identity, status, *paths):
        return {'id': identity, 'status': status, 'title': 't', 'evidence': [{'path': path, 'line': 1, 'sha256': 'x'} for path in paths]}

    def push(self, *lines, remote='origin', env=None):
        """The hook as Git calls it: the remote name and address as arguments, the refs on stdin."""
        return subprocess.run(['sh', 'githooks/pre-push', remote, str(self.remote)], cwd=self.repo, input='\n'.join(lines) + '\n', text=True,
                              capture_output=True, env=dict(ENV, **(env or {})))

    def line(self, local, remote=None, ref='refs/heads/main'):
        return '%s %s %s %s' % (ref, local, ref, remote or self.first)

    def snapshot(self):
        return sorted(str(p.relative_to(self.repo)) for p in self.repo.rglob('*') if '.git' not in p.relative_to(self.repo).parts)


class PushGate(Repository):
    def test_a_repository_without_a_stored_review_is_stopped_with_the_finished_message(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        done = self.push(self.line(head))
        self.assertEqual((1, ''), (done.returncode, done.stdout))
        self.assertTrue(done.stderr.startswith('The push action was stopped, because there is no stored review of this repository yet'), done.stderr)
        self.assertIn('run the review again on the clean working copy and then push', done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def test_the_message_is_german_when_the_saved_operator_language_is_german(self):
        self.write('.project/operator.json', json.dumps({'schema_version': 1, 'operator_language': 'de'}))
        self.write('a.txt', 'a')
        done = self.push(self.line(self.commit('second')))
        self.assertTrue(done.stderr.startswith('Die Aktion push wurde abgebrochen, weil dieses Repository noch keine gespeicherte Prüfung hat'), done.stderr)

    def test_a_full_review_of_the_pushed_tree_lets_the_push_pass_in_silence(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head)
        done = self.push(self.line(head))
        self.assertEqual((0, '', ''), (done.returncode, done.stdout, done.stderr))

    def test_a_full_review_that_checked_only_some_requirements_covers_the_push_too(self):  # R67: the gate does not read the count
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head, completeness={'checked': 1, 'total': 59, 'unchecked': ['R%d' % number for number in range(2, 60)]})
        done = self.push(self.line(head))
        self.assertEqual((0, '', ''), (done.returncode, done.stdout, done.stderr))

    def test_a_review_of_another_state_does_not_cover_but_the_same_tree_under_another_commit_does(self):
        self.write('a.txt', 'a')
        reviewed = self.commit('second')
        self.report('20260101T000001Z', reviewed)
        self.write('a.txt', 'changed')
        head = self.commit('third')
        stopped = self.push(self.line(head))
        self.assertEqual(1, stopped.returncode)
        self.assertIn('does not cover the state that is pushed (commit %s)' % head[:12], stopped.stderr)
        self.git(self.repo, 'reset', '-q', '--hard', reviewed)
        self.git(self.repo, 'commit', '-q', '--amend', '-m', 'reworded')
        self.assertEqual(0, self.push(self.line(self.git(self.repo, 'rev-parse', 'HEAD'))).returncode)

    def test_reviews_of_the_changes_cover_through_an_unbroken_chain_down_to_a_full_review(self):
        self.write('a.txt', 'a')
        second = self.commit('second')
        self.report('20260101T000001Z', self.first)
        self.report('20260101T000002Z', second, 'delta', self.first, self.first, ['a.txt'])
        self.assertEqual(0, self.push(self.line(second)).returncode)
        self.write('b.txt', 'b')
        third = self.commit('third')
        self.report('20260101T000003Z', third, 'delta', second, self.first, ['b.txt'])
        self.assertEqual(0, self.push(self.line(third)).returncode)
        broken = self.repo / '.project/review/20260101T000002Z.json'
        broken.unlink()
        self.assertEqual(1, self.push(self.line(third)).returncode)

    def test_a_review_made_with_other_content_in_its_changed_files_does_not_cover(self):
        self.write('a.txt', 'a')
        second = self.commit('second')
        self.report('20260101T000001Z', self.first)
        self.report('20260101T000002Z', second, 'delta', self.first, self.first, ['a.txt'])
        path = self.repo / '.project/review/20260101T000002Z.json'
        data = json.loads(path.read_text())
        data['delta']['hashes']['a.txt'] = '0' * 64  # reviewed with another content than the one that is pushed
        path.write_text(json.dumps(data))
        done = self.push(self.line(second))
        self.assertEqual(1, done.returncode)
        self.assertIn('does not cover the state that is pushed', done.stderr)

    def test_a_confirmed_finding_in_a_pushed_file_stops_one_in_an_earlier_file_and_an_open_one_do_not(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head, findings=[self.finding('1.1', 'confirmed', 'a.txt'), self.finding('1.2', 'confirmed', 'old.txt'),
                                                         self.finding('1.3', 'open', 'a.txt')])
        stopped = self.push(self.line(head))
        self.assertEqual(1, stopped.returncode)
        self.assertIn('has confirmed findings in files of this push (1.1)', stopped.stderr)
        self.assertNotIn('1.2', stopped.stderr)
        self.report('20260101T000002Z', head, findings=[self.finding('1.1', 'fixed', 'a.txt'), self.finding('1.2', 'confirmed', 'old.txt'),
                                                         self.finding('1.3', 'open', 'a.txt')])
        passed = self.push(self.line(head))
        self.assertEqual(0, passed.returncode)
        self.assertIn('open findings in files of this push: 1.3. They do not stop the push.', passed.stderr)
        self.assertNotIn('1.2', passed.stderr)

    def test_a_new_branch_is_judged_by_the_commits_no_remote_branch_has(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head, findings=[self.finding('1.1', 'confirmed', 'a.txt'), self.finding('1.2', 'confirmed', 'old.txt')])
        stopped = self.push(self.line(head, ZERO, 'refs/heads/feature'))
        self.assertIn('(1.1)', stopped.stderr)
        self.assertNotIn('1.2', stopped.stderr)

    def test_checks_run_on_the_exported_pushed_state_not_on_the_working_copy(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head)
        self.write('BAD', 'uncommitted')  # in the working copy only
        self.assertEqual(0, self.push(self.line(head)).returncode)
        bad = self.commit('bad')
        self.report('20260101T000002Z', bad)
        done = self.push(self.line(bad))
        self.assertEqual(1, done.returncode)
        self.assertIn('the checks of the repository report problems in the state that is pushed', done.stderr)

    def test_the_metadata_check_of_the_pushed_state_must_pass_too(self):
        self.write('scripts/plugin.py', 'import sys\nsys.exit(1)\n')
        head = self.commit('second')
        self.report('20260101T000001Z', head)
        self.assertIn('problems in the state that is pushed', self.push(self.line(head)).stderr)

    def test_a_stored_review_in_another_format_is_refused_with_its_path_and_left_alone(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head, schema_version=1)
        before = (self.repo / '.project/review/20260101T000001Z.json').read_bytes()
        done = self.push(self.line(head))
        self.assertEqual(1, done.returncode)
        self.assertIn(str(self.repo / '.project/review/20260101T000001Z.json') + ' has a format this version does not read', done.stderr)
        self.assertEqual(before, (self.repo / '.project/review/20260101T000001Z.json').read_bytes())

    def test_a_push_without_new_commits_or_only_deleting_refs_passes_without_any_review(self):
        self.assertEqual(0, self.push(self.line(self.first)).returncode)
        self.assertEqual(0, self.push('refs/heads/gone %s refs/heads/gone %s' % (ZERO, self.first)).returncode)

    def test_an_unreadable_list_of_refs_is_stopped_and_a_gate_without_input_passes(self):
        self.assertIn('Git handed over an unreadable list', self.push('garbage').stderr)
        self.assertEqual(0, subprocess.run(['sh', 'githooks/pre-push', 'origin', str(self.remote)], cwd=self.repo, input='', text=True,
                                           capture_output=True, env=ENV).returncode)

    def test_the_hook_writes_nothing_into_the_repository_and_leaves_the_working_copy_as_it_was(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head, findings=[self.finding('1.1', 'open', 'a.txt')])
        self.write('dirty.txt', 'uncommitted')
        before, status = self.snapshot(), self.git(self.repo, 'status', '--porcelain')
        self.push(self.line(head))
        self.assertEqual(before, self.snapshot())
        self.assertEqual(status, self.git(self.repo, 'status', '--porcelain'))
        self.assertEqual([], list(self.repo.rglob('__pycache__')))

    def attributes(self, text, folder=''):
        self.write(folder + '.gitattributes', text)
        self.write(folder + 'a.txt', 'a')
        head = self.commit('attributes')
        self.report('20260101T000001Z', head)
        return head

    def test_a_rule_for_exporting_files_stops_the_push_whatever_the_review_says(self):
        for text, folder in (('old.txt export-ignore\n', ''), ('a.txt export-subst\n', ''), ('*.txt export-ignore\n', 'sub/')):
            with self.subTest(text=text, folder=folder):
                self.git(self.repo, 'reset', '-q', '--hard', self.first)
                shutil.rmtree(self.repo / '.project/review', ignore_errors=True)
                head = self.attributes(text, folder)
                done = self.push(self.line(head))
                self.assertEqual((1, ''), (done.returncode, done.stdout))
                self.assertIn('The push action was stopped, because the file %s.gitattributes sets rules for exporting files' % folder, done.stderr)
                self.assertIn('Nothing was changed.', done.stderr)

    def test_other_attributes_do_not_stop_the_push(self):
        head = self.attributes('* -text\n*.txt eol=lf\n')
        self.assertEqual(0, self.push(self.line(head)).returncode)

    def test_the_rule_must_be_in_the_pushed_commit_not_in_the_working_copy_only(self):
        head = self.attributes('* -text\n')
        self.write('.gitattributes', 'a.txt export-ignore\n')  # uncommitted
        self.assertEqual(0, self.push(self.line(head)).returncode)

    def test_a_rule_for_exporting_files_in_the_clone_stops_the_push_too(self):
        head = self.attributes('* -text\n')
        (self.repo / '.git/info').mkdir(exist_ok=True)
        (self.repo / '.git/info/attributes').write_text('a.txt export-ignore\n', encoding='utf-8')
        done = self.push(self.line(head))
        self.assertEqual((1, ''), (done.returncode, done.stdout))
        self.assertIn('The push action was stopped, because the file ', done.stderr)
        self.assertIn('.git/info/attributes sets rules for exporting files', done.stderr)
        self.assertIn('Nothing was changed.', done.stderr)

    def test_a_clean_attributes_file_of_the_clone_does_not_stop_the_push(self):
        head = self.attributes('* -text\n')
        (self.repo / '.git/info').mkdir(exist_ok=True)
        (self.repo / '.git/info/attributes').write_text('*.txt eol=lf\n', encoding='utf-8')
        self.assertEqual(0, self.push(self.line(head)).returncode)

    def test_a_state_that_git_cannot_deliver_stops_the_push_with_the_finished_message(self):
        self.write('a.txt', 'a')
        head = self.commit('second')
        self.report('20260101T000001Z', head)
        tree = self.git(self.repo, 'rev-parse', head + '^{tree}')
        loose = self.repo / '.git/objects' / tree[:2] / tree[2:]
        self.assertTrue(loose.is_file())
        loose.chmod(0o600)
        loose.unlink()
        done = self.push(self.line(head))
        self.assertEqual((1, ''), (done.returncode, done.stdout))
        self.assertTrue(done.stderr.startswith('The push action was stopped, because the state that is pushed cannot be read from Git'), done.stderr)
        self.assertIn('Then push again.', done.stderr)
        self.assertNotIn('Traceback', done.stderr)


if __name__ == '__main__':
    unittest.main()

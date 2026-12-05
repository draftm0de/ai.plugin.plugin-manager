"""R51: one script per check; make, CI and the pre-commit hook call the same ones; the copies are identical."""
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / 'skills/_shared/templates'
CHECKS = {'plugin': ['structure', 'standards', 'conventions', 'docs', 'hashes'], 'marketplace': ['structure', 'standards', 'docs']}


def called(path):
    return re.findall(r'scripts/verify/(\w+)\.py', path.read_text(encoding='utf-8'))


class CheckScripts(unittest.TestCase):
    def test_make_ci_and_pre_commit_call_the_same_checks_of_their_kind(self):
        for kind, names in CHECKS.items():
            base = TEMPLATES / kind / 'sync'
            with self.subTest(kind=kind):
                self.assertEqual(names + ['scope'], called(base / 'Makefile'))
                self.assertEqual(names, called(base / '.github/workflows/dm-verify.yml'))
        self.assertEqual(CHECKS['plugin'], called(TEMPLATES / 'plugin/sync/githooks/pre-commit'))

    def test_the_ci_runs_the_tests_and_the_host_check_directly_and_without_make(self):  # R44
        host = {'plugin': 'python3 -B scripts/plugin.py check', 'marketplace': 'python3 -B scripts/marketplace.py check'}
        for kind in CHECKS:
            workflow = (TEMPLATES / kind / 'sync/.github/workflows/dm-verify.yml').read_text(encoding='utf-8')
            steps = re.findall(r'^\s*- run: (.+)$', workflow, re.M)
            with self.subTest(kind=kind):
                self.assertIn('python3 -B scripts/run_tests.py', steps)
                self.assertIn(host[kind], steps)
                self.assertEqual([], [step for step in steps if not step.startswith('python3 -B scripts/')])
                self.assertNotRegex(workflow, r'\bmake\b')

    def test_every_delivered_script_is_identical_to_the_manager_runtime(self):
        for kind in CHECKS:
            folder = TEMPLATES / kind / 'sync/scripts/verify'
            names = sorted(p.name for p in folder.glob('*.py'))
            self.assertEqual(sorted(n + '.py' for n in CHECKS[kind] + ['common', 'scope']), names)
            for name in names:
                runtime = (ROOT / 'skills/_shared/scripts/verify' / name).read_bytes()
                with self.subTest(kind=kind, script=name):
                    self.assertEqual(runtime, (folder / name).read_bytes())
                    self.assertEqual(runtime, (ROOT / 'scripts/verify' / name).read_bytes())
        self.assertEqual((ROOT / 'scripts/build_hashes.py').read_bytes(), (TEMPLATES / 'plugin/sync/scripts/build_hashes.py').read_bytes())


    def test_every_check_runs_alone_and_leaves_the_tree_unchanged(self):  # R51
        for kind, names in CHECKS.items():
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                repo = Path(directory).resolve() / kind
                shutil.copytree(TEMPLATES / kind / 'sync', repo, ignore=shutil.ignore_patterns('__pycache__'))
                (repo / 'skills/_shared/scripts').mkdir(parents=True, exist_ok=True)
                (repo / 'skills/_shared/messages/base').mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / 'skills/_shared/scripts/messages_base.py', repo / 'skills/_shared/scripts/messages_base.py')
                for name in ('de.json', 'en.json', 'neutral.json'):
                    shutil.copy2(ROOT / 'skills/_shared/messages/base' / name, repo / 'skills/_shared/messages/base' / name)
                before = tree(repo)
                for name in names + ['scope']:  # scope.py is the sixth check of every kind (R51)
                    result = subprocess.run([sys.executable, '-B', 'scripts/verify/%s.py' % name, '--source', str(repo)], cwd=repo,
                                            capture_output=True, text=True)
                    with self.subTest(script=name):
                        self.assertIn(result.returncode, (0, 1), result.stderr)
                        self.assertNotIn('Traceback', result.stderr)
                        self.assertEqual(before, tree(repo))
                subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)  # scope.py reads the file list from Git when there is one
                subprocess.run(['git', 'add', '-A'], cwd=repo, check=True)
                before = tree(repo)
                result = subprocess.run([sys.executable, '-B', 'scripts/verify/scope.py', '--source', str(repo)], cwd=repo, capture_output=True, text=True)
                with self.subTest(script='scope in a Git repository'):
                    self.assertIn(result.returncode, (0, 1), result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
                    self.assertEqual(before, tree(repo))

    def test_no_check_script_names_the_plugin_that_manages_the_repository(self):  # R61: the name comes from the texts, never from the code
        for path in sorted((ROOT / 'skills/_shared/scripts/verify').glob('*.py')):
            with self.subTest(script=path.name):
                self.assertNotIn('plugin-manager', path.read_text(encoding='utf-8'))


def tree(root):
    """Every path with its content hash and modification time: a check that writes anything changes this."""
    return {path.relative_to(root).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None, path.stat().st_mtime_ns)
            for path in sorted(root.rglob('*'))}

if __name__ == '__main__':
    unittest.main()

"""R51: every delivered check script runs on its own and writes nothing."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
TEMPLATES = ROOT / 'skills/_shared/templates'
CHECKS = {'plugin': ['structure', 'standards', 'conventions', 'docs', 'hashes'], 'marketplace': ['structure', 'standards', 'docs']}


def tree(root):
    """Every path with its content hash and modification time: a check that writes anything changes this."""
    return {path.relative_to(root).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None, path.stat().st_mtime_ns)
            for path in sorted(root.rglob('*'))}


class CheckRuns(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()

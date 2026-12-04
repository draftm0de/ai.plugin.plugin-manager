"""R60: the evidence helper names every public text, page, source and test and every other public file, and leaves private and ignored files out."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
CHECKS = ROOT / 'skills/_shared/scripts/verify'
sys.path.insert(0, str(ROOT / 'skills/_shared/scripts'))
import messages_base  # noqa: E402

TEXTS = messages_base.Texts(ROOT / 'skills/_shared/messages')


def helper():
    sys.path.insert(0, str(CHECKS))
    try:
        spec = importlib.util.spec_from_file_location('scope_evidence_helper', CHECKS / 'scope.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(CHECKS))


FILES = ('README.md', 'docs/en/skills.md', 'commands/example.md', 'skills/example/SKILL.md',
         'skills/example/scripts/run.py', 'tests/unit/test_run.py', 'tests/fixtures/data.md',
         'skills/example/state.md', '.local/notes.md', 'docs/private/secret.md',
         'skills/_shared/messages/plugin/en.json', 'AGENTS.md', 'SCOPE.md', 'Makefile')


class ScopeEvidenceTests(unittest.TestCase):
    def repository(self, directory, git=True):
        root = Path(directory).resolve()
        for name in FILES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('fictional\n')
        (root / '.gitignore').write_text('docs/private/\n')
        if git:
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
        return root

    def test_inventory_lists_public_files_only(self):
        with tempfile.TemporaryDirectory() as directory:
            found = helper().inventory(self.repository(directory))
        self.assertEqual({'texts': ['commands/example.md', 'skills/example/SKILL.md'],
                          'documentation': ['README.md', 'docs/en/skills.md'],
                          'sources': ['skills/example/scripts/run.py'],
                          'tests': ['tests/unit/test_run.py'],
                          'other': ['.gitignore', 'AGENTS.md', 'Makefile', 'skills/_shared/messages/plugin/en.json']}, found)

    def test_inventory_admits_only_the_closed_list_of_dot_entries(self):  # R60
        with tempfile.TemporaryDirectory() as directory:
            root = self.repository(directory)
            for name in ('.github/workflows/x.yml', '.gitattributes', '.idea/a.xml', '.claude/worktrees/w/f.md', '.project/review/r.json', 'skills/.hidden/x.md', 'docs/.gitignore'):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text('fictional\n')
            found = helper().inventory(root)
        self.assertEqual(['.gitattributes', '.github/workflows/x.yml', '.gitignore', 'AGENTS.md', 'Makefile', 'skills/_shared/messages/plugin/en.json'], found['other'])

    def test_without_git_there_is_no_inventory_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.repository(directory, git=False)
            before = sorted(root.rglob('*'))
            result = helper().scope_review(root, texts=TEXTS)
            self.assertEqual(before, sorted(root.rglob('*')))
        self.assertIsNone(result['inventory'])


if __name__ == '__main__':
    unittest.main()

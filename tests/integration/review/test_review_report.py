"""R65: the shipped command line of the report helper writes only below `.project/review/` and keeps everything else."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
SCRIPT = ROOT / 'skills/_shared/scripts/review_report.py'
DRAFT = {'commit': 'c0ffee', 'mode': 'full', 'base': None, 'full_base': 'c0ffee', 'delta': None, 'escalation': ['no_report'], 'completeness': {'checked': 2, 'total': 2, 'unchecked': []}, 'groups': [{'id': 'G1', 'title': 'First'}],
         'findings': [{'id': '1.1', 'group': 'G1', 'size': 'M', 'requirements': ['R9'], 'title': 'A title', 'expected': 'E',
                       'observed': 'O', 'evidence': [{'path': 'src/a.txt', 'line': 1}], 'proposal': 'P', 'test': 'T',
                       'class': 'open', 'managed': True, 'verdict': 'unclear', 'reason': 'R'}], 'not_read': []}


def tree(root):
    return {str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None) for p in sorted(root.rglob('*'))}


class Base(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.base = Path(box.name)
        self.root = self.base / 'repo'
        (self.root / 'src').mkdir(parents=True)
        (self.root / 'src/a.txt').write_text('fictional\n')
        (self.root / '.gitignore').write_text('/.project/operator.json\n/.project/review/\n')
        (self.root / '.project').mkdir()
        (self.root / '.project/operator.json').write_text('{"schema_version": 1, "operator_language": "en"}')
        self.draft = self.base / 'draft.json'
        self.draft.write_text(json.dumps(DRAFT))

    def call(self, *args):
        run = subprocess.run([sys.executable, '-B', str(SCRIPT), *args], capture_output=True, text=True, cwd=self.base)
        return run.returncode, run.stdout, run.stderr

    def save(self):
        code, out, _ = self.call('save', '--target', str(self.root), '--input', str(self.draft))
        self.assertEqual(0, code)
        return json.loads(out)['report']


class WritingTests(Base):
    def test_save_adds_exactly_one_report_below_the_review_folder(self):
        before = tree(self.root)
        name = self.save()
        added = {k for k in tree(self.root)} - set(before)
        self.assertEqual({'.project/review', '.project/review/' + name}, added)
        self.assertEqual({k: v for k, v in before.items()}, {k: v for k, v in tree(self.root).items() if k in before})

    def test_status_change_rewrites_only_that_report_and_keeps_the_others(self):
        self.save()
        (self.root / '.project/review/notes.txt').write_text('mine')
        second = self.save()
        before = tree(self.root)
        code, out, _ = self.call('set-status', '--target', str(self.root), '--report', second, '--finding', '1.1', '--status', 'confirmed')
        after = tree(self.root)
        self.assertEqual(0, code)
        self.assertEqual({'.project/review/' + second}, {k for k in after if after[k] != before.get(k)})
        self.assertEqual('confirmed', json.loads((self.root / '.project/review' / second).read_text())['findings'][0]['status'])

    def test_a_refused_call_writes_nothing_and_prints_the_finished_message(self):
        (self.root / '.gitignore').write_text('/.project/operator.json\n')
        before = tree(self.root)
        code, out, err = self.call('save', '--target', str(self.root), '--input', str(self.draft), '--message-language', 'de')
        self.assertEqual((1, ''), (code, out))
        self.assertIn('konnte nicht abgeschlossen werden, weil', err)
        self.assertIn('/plugin-manager:review (in Codex: $plugin-manager:review) erneut auf', err)
        self.assertEqual(before, tree(self.root))
        (self.root / '.gitignore').write_text('/.project/review/\n')
        broken = dict(DRAFT, findings=[dict(DRAFT['findings'][0], size='XL')])
        self.draft.write_text(json.dumps(broken))
        before = tree(self.root)
        code, _, err = self.call('save', '--target', str(self.root), '--input', str(self.draft))
        self.assertEqual(1, code)
        self.assertIn('finding 1.1 has a value that is not allowed', err)
        self.assertEqual(before, tree(self.root))


class ReadingTests(Base):
    def test_show_refuted_and_render_write_nothing(self):
        name = self.save()
        before = tree(self.root)
        for args in (['show'], ['show', '--status', 'open'], ['refuted'], ['carried'], ['render'], ['render', '--message-language', 'de']):
            code, out, err = self.call(*args, '--target', str(self.root), *(['--report', name] if args[0] in ('show', 'render') else []))
            self.assertEqual((0, ''), (code, err), args)
            self.assertTrue(out, args)
        self.assertEqual(before, tree(self.root))

    def test_german_view_uses_the_german_words(self):
        name = self.save()
        _, out, _ = self.call('render', '--target', str(self.root), '--report', name, '--message-language', 'de')
        self.assertIn('Erwartet: E', out)
        self.assertIn('offen', out)

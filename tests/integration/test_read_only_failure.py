"""R26: an unexpected failure of a command that only reads says that nothing was changed; a command that writes says that this is not known."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
for folder in ('skills/_shared/scripts', 'skills/_shared/scripts/verify', 'skills/setup/scripts', 'skills/modify/scripts'):
    sys.path.insert(0, str(ROOT / folder))
import messages_base  # noqa: E402
import modify  # noqa: E402
import review_delta  # noqa: E402
from runtime_context import resolve  # noqa: E402
from state import cli  # noqa: E402

NOTHING = {'en': 'Nothing was changed.', 'de': 'Es wurde nichts geändert.'}
UNSURE = {'en': 'Whether anything was changed is not known.', 'de': 'Ob etwas geändert wurde, ist nicht bekannt.'}


def stderr_of(main, argv, ctx):
    err = io.StringIO()
    with mock.patch.object(sys, 'stderr', err):
        status = main(argv, ctx)
    return status, err.getvalue()


class ReadOnlyCommandsSayNothingWasChanged(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.folder = box.name

    def check(self, main, argv, ctx, patched, expected):
        for language in ('en', 'de'):
            with self.subTest(argv=argv, language=language), patched:
                status, text = stderr_of(main, argv + ['--message-language', language], ctx)
                self.assertEqual(1, status)
                self.assertIn('the cause is not known' if language == 'en' else 'die Ursache nicht bekannt ist', text)
                self.assertIn(expected[language], text)
                other = UNSURE if expected is NOTHING else NOTHING
                self.assertNotIn(other[language], text)

    def test_review_delta_reads_only(self):
        ctx = resolve(ROOT / 'skills/_shared/scripts/review_delta.py')
        self.check(review_delta.main, ['delta', '--target', self.folder], ctx,
                   mock.patch.object(review_delta, 'delta', side_effect=RuntimeError('boom')), NOTHING)

    def test_the_setup_operations_that_read_say_nothing_was_changed(self):
        ctx = resolve(ROOT / 'skills/setup/scripts/setup_state.py')
        for argv in (['status', '--target', self.folder], ['questions', '--target', self.folder]):
            patched = mock.patch.object(cli.reporting, 'read_status', side_effect=RuntimeError('boom')) if argv[0] == 'status' \
                else mock.patch.object(cli.questions, 'questions', side_effect=RuntimeError('boom'))
            self.check(cli.main, argv, ctx, patched, NOTHING)

    def test_a_setup_operation_that_writes_says_it_is_not_known(self):
        ctx = resolve(ROOT / 'skills/setup/scripts/setup_state.py')
        self.check(cli.main, ['setup', '--target', self.folder], ctx,
                   mock.patch.object(cli.skeleton, 'setup', side_effect=RuntimeError('boom')), UNSURE)

    def test_modify_says_nothing_was_changed_only_for_a_dry_run(self):
        ctx = resolve(ROOT / 'skills/modify/scripts/modify.py')
        patched = lambda: mock.patch.object(modify, 'modify', side_effect=RuntimeError('boom'))
        self.check(modify.main, ['--root', self.folder, '--name', 'demo', '--dry-run'], ctx, patched(), NOTHING)
        self.check(modify.main, ['--root', self.folder, '--name', 'demo'], ctx, patched(), UNSURE)


if __name__ == '__main__':
    unittest.main()

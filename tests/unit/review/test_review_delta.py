"""R66: reading the requirements of a scope text and the lock of the synced files, with invented content."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tests.support import bound  # noqa: F401  (puts the shared scripts on the path)
import review_delta as rd
from runtime_context import Context

SCOPE = """# Scope

## R1: First

Status: confirmed
Acceptance: first
Source: src/a.py
Test: tests/test_a.py
Test: tests/test_b.py

## R10: Tenth

Status: draft
Acceptance: tenth
"""


class RequirementTests(unittest.TestCase):
    def test_the_requirements_name_their_source_and_test_files_and_nothing_else(self):
        found = rd.requirements_of(SCOPE)
        self.assertEqual(['R1', 'R10'], list(found))
        self.assertEqual({'src/a.py', 'tests/test_a.py', 'tests/test_b.py'}, found['R1'][1])
        self.assertEqual(set(), found['R10'][1])

    def test_the_hash_is_that_of_the_section_without_the_white_space_around_it(self):
        first = rd.requirements_of(SCOPE)['R1'][0]
        self.assertEqual(first, rd.requirements_of(SCOPE.replace('\n## R10', '\n\n\n## R10'))['R1'][0])
        self.assertNotEqual(first, rd.requirements_of(SCOPE.replace('Acceptance: first', 'Acceptance: other'))['R1'][0])
        body = ' First\n\nStatus: confirmed\nAcceptance: first\nSource: src/a.py\nTest: tests/test_a.py\nTest: tests/test_b.py'
        self.assertEqual(hashlib.sha256(body.strip().encode()).hexdigest(), first)

    def test_a_text_without_requirements_has_none(self):
        self.assertEqual({}, rd.requirements_of(''))
        self.assertEqual({}, rd.requirements_of('# Title\n\nSource: src/a.py\n'))


def context(plugin):
    """A context of an invented plugin; only its name matters here."""
    return Context('/fictional/skills/_shared/scripts', '/fictional/skills/_shared', '/fictional', None, plugin)


class LockTests(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.root = Path(box.name)
        self.ctx = context('fictional-suite')
        (self.root / '.project/plugins/fictional-suite').mkdir(parents=True)
        self.lock = self.root / '.project/plugins/fictional-suite/skeleton.json'

    def test_the_lock_lies_under_the_name_of_the_plugin_of_the_context(self):
        self.assertEqual(Path('.project/plugins/fictional-suite/skeleton.json'), rd.lock_path(self.ctx))
        self.assertEqual(Path('.project/plugins/other-suite/skeleton.json'), rd.lock_path(context('other-suite')))

    def test_the_lock_of_another_plugin_name_is_not_read(self):
        self.lock.write_text(json.dumps({'schema_version': 2, 'files': {'Makefile': {}}}))
        self.assertEqual({'Makefile'}, rd.synced_paths(self.root, self.ctx))
        self.assertEqual(set(), rd.synced_paths(self.root, context('other-suite')))

    def test_the_paths_of_the_lock_are_the_synced_files(self):
        self.lock.write_text(json.dumps({'schema_version': 2, 'files': {'Makefile': {}, 'docs/standards/coding.md': {}}}))
        self.assertEqual({'Makefile', 'docs/standards/coding.md'}, rd.synced_paths(self.root, self.ctx))

    def test_a_missing_unreadable_or_foreign_lock_names_no_file(self):
        self.assertEqual(set(), rd.synced_paths(self.root, self.ctx))
        for text in ('not json', '[]', '{"files": []}', '{}'):
            self.lock.write_text(text)
            self.assertEqual(set(), rd.synced_paths(self.root, self.ctx), text)
        self.lock.unlink()
        self.lock.symlink_to(self.root / 'elsewhere')
        self.assertEqual(set(), rd.synced_paths(self.root, self.ctx))


class PathTests(unittest.TestCase):
    def test_private_and_generated_places_are_not_public(self):
        for name in ('.git/config', '.project/review/a.json', '.idea/x.xml', 'src/__pycache__/a.pyc'):
            self.assertFalse(rd.public(name), name)
        for name in ('src/a.py', '.github/workflows/x.yml', 'docs/a.md'):
            self.assertTrue(rd.public(name), name)

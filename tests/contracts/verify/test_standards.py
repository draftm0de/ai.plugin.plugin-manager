"""R27: the standards come with every plugin, identical, and verify finds a missing, changed or copied standard."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

R = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
sys.path.insert(0, str(R / 'skills/_shared/scripts'))
from tests.support.bound import plugin_audit as audit
from tests.support.bound import verify as skill_verify
from tests.support.bound import make_context, workflows

NAMES = ('coding.md', 'messages.md', 'testing.md', 'skills.md', 'documents.md')
SOURCE = R / 'skills/_shared/templates/plugin/sync/docs/standards'


class StandardsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name).resolve()
        source = root / 'source'
        source.mkdir()
        (source / 'SKILL.md').write_text('---\nname: fictional-example\ndescription: A fictional test capability.\n---\n# Example\n')
        self.plugin = root / 'plugin'
        audit.scaffold_plugin(source, self.plugin, languages=['de', 'en'], repository='https://github.com/example/fictional', author='Fictional Team')
        workflows.complete_skeleton_documentation(self.plugin, 'Fictional')  # finished pages, as a real creation leaves them

    def status(self):
        return {c['id']: c['status'] for c in audit.audit(self.plugin)['checks'] if c['id'].startswith('standards:')}

    def test_a_new_plugin_has_the_five_standards_identical_to_the_managed_ones(self):
        for name in NAMES:
            self.assertEqual((SOURCE / name).read_bytes(), (self.plugin / 'docs/standards' / name).read_bytes(), name)
        self.assertEqual({'standards:' + n: 'pass' for n in NAMES} | {'standards:AGENTS.md': 'pass', 'standards:scope': 'pass'}, self.status())
        agents = (self.plugin / 'AGENTS.md').read_text()
        for name in NAMES:
            self.assertIn('\n@docs/standards/' + name, agents)
        self.assertIn('\n@CUSTOM.AGENTS.md', agents)
        self.assertEqual('@AGENTS.md', (self.plugin / 'CLAUDE.md').read_text().split('-->')[1].strip())

    def test_a_missing_or_changed_standard_is_a_finding(self):
        (self.plugin / 'docs/standards/coding.md').write_text('my own rules\n')
        (self.plugin / 'docs/standards/testing.md').unlink()
        found = self.status()
        self.assertEqual(('fail', 'fail'), (found['standards:coding.md'], found['standards:testing.md']))
        self.assertEqual('pass', found['standards:messages.md'])
        self.assertFalse(audit.audit(self.plugin)['structurally_valid'])

    def test_agents_md_is_the_managed_one_and_plugin_specific_text_belongs_into_custom_agents_md(self):  # R28
        agents = self.plugin / 'AGENTS.md'
        agents.write_text(agents.read_text() + '\nMy own rule.\n')
        self.assertEqual('fail', self.status()['standards:AGENTS.md'])
        self.assertTrue((self.plugin / 'CUSTOM.AGENTS.md').is_file())

    def test_the_calls_in_the_messages_of_the_audit_come_from_the_context_in_both_languages(self):  # R61
        (self.plugin / 'AGENTS.md').write_text('changed\n')
        (self.plugin / 'docs/standards/coding.md').write_text('changed\n')
        (self.plugin / 'Makefile').write_text('changed\n')
        for language in ('en', 'de'):
            report = audit.audit(self.plugin, ctx=make_context(plugin='other-name'), language=language)
            messages = {c['id']: c['message'] for c in report['checks']}
            for check in ('standards:AGENTS.md', 'standards:coding.md', 'installer:make'):
                with self.subTest(language=language, check=check):
                    self.assertIn('/other-name:setup (in Codex: $other-name:setup)', messages[check])
                    self.assertNotIn('plugin-manager', messages[check])
            self.assertIn('/other-name:review (in Codex: $other-name:review)', messages['standards:scope'])
        self.assertIn('Missing or changed', {c['id']: c['message'] for c in audit.audit(self.plugin)['checks']}['standards:AGENTS.md'])
        self.assertIn('Fehlt oder wurde geändert', {c['id']: c['message'] for c in audit.audit(self.plugin, language='de')['checks']}['standards:AGENTS.md'])

    def test_the_skill_standard_says_when_a_skill_writes_on_the_order_and_when_it_asks_first(self):  # R56
        text = ' '.join((SOURCE / 'skills.md').read_text().split())
        self.assertIn("A concrete order is the person's approval for exactly the change it names", text)
        self.assertIn('writes it without asking again', text)
        self.assertIn('asks first and waits for an explicit yes', text)
        for case in ('a script changes files the order does not make evident', "the person's own content would be lost",
                     'an effect the order does not name leaves the working copy (commit, push, publishing, installation)',
                     'Costs are always confirmed'):
            self.assertIn(case, text)
        self.assertNotIn('shows the consequences first and writes only after an explicit yes', text)

    def test_the_layers_are_separated_by_what_is_checked_and_with_what(self):  # R57, R31, R59
        text = ' '.join((SOURCE / 'testing.md').read_text().split())
        for sentence in ('| `tests/native/` | a real external tool, such as npm or a host command that asks no model | isolated profiles; no model, no sign-in |',
                         'Whenever a model answers, a host run included, it is a model test under `tests/behavior/`.',
                         'No test and no runner reads the live web', 'what a plugin does for the person, such as searching, reading or crawling websites, is not restricted',
                         'A model is started only through the managed `tests/behavior/model_call.py`.',
                         'A plugin may have runners of its own beside it', 'Reading is not restricted there, and every such run says so.'):
            self.assertIn(sentence, text)
        self.assertIn('`make test` runs unit, integration and contracts only, never native or model tests', text)

    def test_every_call_names_plugin_and_skill_also_with_a_single_skill(self):  # R58
        from tests.support.bound import documentation
        text = ' '.join((SOURCE / 'skills.md').read_text().split())
        self.assertIn('Every call names plugin and skill (`/plugin:skill`), also when the plugin has exactly one skill.', text)
        for language in ('de', 'en'):
            entry = documentation.skill_entries(self.plugin, language, 'fictional-plugin', ['only-skill'])
            self.assertIn('`/fictional-plugin:only-skill` · Codex: `$fictional-plugin:only-skill`', entry)
            self.assertIn('[/fictional-plugin:only-skill – ', entry)
            self.assertNotIn('`/fictional-plugin`', entry)

    def test_a_standard_copied_into_the_scope_is_a_finding(self):
        line = next(l.strip() for l in (SOURCE / 'coding.md').read_text().splitlines() if len(l.strip()) >= 60)
        scope = self.plugin / 'SCOPE.md'
        scope.write_text(scope.read_text() + '\n' + line + '\n')
        self.assertEqual('fail', self.status()['standards:scope'])

    def test_standard_text_copied_into_custom_agents_md_is_a_finding_and_a_missing_custom_file_is_valid(self):  # R28
        custom = self.plugin / 'CUSTOM.AGENTS.md'
        self.assertTrue(custom.is_file())
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])
        line = next(l.strip() for l in (SOURCE / 'messages.md').read_text().splitlines() if len(l.strip()) >= 60)
        original = custom.read_bytes()
        custom.write_text(custom.read_text() + '\n' + line + '\n')
        self.assertIn('CUSTOM.AGENTS.md copies text of a standard', ' '.join(skill_verify.verify(self.plugin, 'plugin')['errors']))
        custom.write_bytes(original)
        custom.unlink()
        result = skill_verify.verify(self.plugin, 'plugin')
        self.assertNotIn('CUSTOM.AGENTS.md', ' '.join(result.get('errors', [])))

    def test_the_verify_skill_reports_a_missing_changed_or_unreferenced_standard_and_a_copy_in_scope(self):  # R27
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])
        standard = self.plugin / 'docs/standards/coding.md'
        original = standard.read_bytes()
        standard.write_text('my own rules\n')
        self.assertIn('differs from the managed version', ' '.join(skill_verify.verify(self.plugin, 'plugin')['errors']))
        standard.unlink()
        self.assertIn('docs/standards/coding.md is missing or is a link', ' '.join(skill_verify.verify(self.plugin, 'plugin')['errors']))
        standard.write_bytes(original)
        agents = self.plugin / 'AGENTS.md'
        text = agents.read_text()
        agents.write_text(text.split('## Standards')[0])
        self.assertIn('AGENTS.md differs from the managed version', ' '.join(skill_verify.verify(self.plugin, 'plugin')['errors']))
        agents.write_text(text)
        line = next(l.strip() for l in original.decode().splitlines() if len(l.strip()) >= 60)
        scope = self.plugin / 'SCOPE.md'
        scope.write_text(scope.read_text() + '\n' + line + '\n')
        self.assertIn('SCOPE.md copies text of a standard', ' '.join(skill_verify.verify(self.plugin, 'plugin')['errors']))

    def test_the_manager_follows_its_own_standards_and_all_copies_of_the_verifier_agree(self):
        for name in NAMES:
            self.assertEqual((SOURCE / name).read_bytes(), (R / 'docs/standards' / name).read_bytes(), name)
        self.assertTrue(skill_verify.verify(R, 'plugin')['structure_valid'])

    def errors(self):
        return ' '.join(skill_verify.verify(self.plugin, 'plugin').get('errors', []))

    def test_a_plugin_with_exactly_one_skill_needs_no_command_file_and_with_several_each_skill_needs_one(self):  # R32
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])
        second = self.plugin / 'skills/second'
        second.mkdir()
        (second / 'SKILL.md').write_text('---\nname: second\ndescription: A fictional second capability.\n---\n# Second\n')
        self.assertIn('has no command file', self.errors())
        (self.plugin / 'commands').mkdir(exist_ok=True)
        for name in ('fictional-example', 'second'):
            (self.plugin / 'commands' / (name + '.md')).write_text('Run the skill.\n')
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])

    def test_the_failure_layout_exists_only_in_the_message_module(self):  # R32
        script = self.plugin / 'skills/fictional-example/scripts/run.py'
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("MESSAGE = 'The count action could not be completed, because x'\n")
        self.assertIn('builds a failure message itself', self.errors())
        script.write_text("MESSAGE = 'a plain text'\n")
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])
        (script.parent / 'messages.py').write_text("MESSAGE = 'The count action was stopped, because x'\n")  # no file name is exempt
        self.assertIn('builds a failure message itself', self.errors())

    def test_a_failure_raised_as_free_text_is_a_finding_unless_the_same_script_catches_it(self):  # R32
        script = self.plugin / 'skills/fictional-example/scripts/run.py'
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("raise ValueError('The file is broken')\n")
        self.assertIn('raised as free text instead of with a code', self.errors())
        self.assertIn('skills/fictional-example/scripts/run.py:1', self.errors())
        script.write_text("raise OSError('Cannot read: ' + name)\n")
        self.assertIn('raised as free text', self.errors())
        script.write_text("raise ValueError('duplicate key')  # caught here\n")
        self.assertNotIn('raised as free text', self.errors())
        script.write_text("raise ValueError(message)\n")  # only a literal text is recognised
        self.assertNotIn('raised as free text', self.errors())
        for other in ("raise TypeError('The value is wrong')\n", "raise KeyError(f'missing {name}')\n",
                      "raise json.JSONDecodeError('x', '', 0)\n", "raise ValueError(\n    'The file is broken')\n"):  # any class, text on a later line
            script.write_text(other)
            self.assertIn('skills/fictional-example/scripts/run.py:1', self.errors(), other)
        script.write_text("raise TypeError(\n    'The file is broken')  # caught here\n")  # the marker stands on the line of the raise
        self.assertIn('raised as free text', self.errors())
        script.write_text("raise TypeError(  # caught here\n    'The file is broken')\n")
        self.assertNotIn('raised as free text', self.errors())
        script.write_text("raise flow.failure('some_code')\nraise Failure('SOME_CODE')\nraise TypeError(name)\n")  # coded failures are the way
        self.assertNotIn('raised as free text', self.errors())
        for shipped in ('skills/verify/scripts/run.py', 'skills/_shared/templates/marketplace/sync/scripts/tool.py',
                        'skills/_shared/scripts/verify/check.py', 'skills/_shared/templates/plugin/sync/scripts/verify/check.py'):  # the check scripts are no exception
            script = self.plugin / shipped
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("raise ValueError('The file is broken')\n")
            self.assertIn(shipped + ':1', self.errors())
            script.unlink()
        for exempt in ('skills/_shared/templates/plugin/sync/tests/unit/test_x.py',):  # only test code is no runtime code
            script = self.plugin / exempt
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("raise ValueError('A finding')\n")
            self.assertNotIn('raised as free text', self.errors())

    def test_every_failure_code_used_in_the_scripts_needs_a_wording_in_every_language(self):  # R32
        scripts = self.plugin / 'skills/_shared/scripts'
        (scripts / 'work.py').write_text("from messages_base import Failure\nraise Failure('NO_ENTRY_FOR_THIS')\n")
        self.assertIn('have no wording in the message texts: NO_ENTRY_FOR_THIS', self.errors())
        own = self.plugin / 'skills/_shared/messages/plugin'
        own.mkdir(parents=True)

        def word(language, **data):
            (own / (language + '.json')).write_text(json.dumps(data))

        entry = {'failures': {'NO_ENTRY_FOR_THIS': {'cause': '{path} x', 'fix': 'y'}}}
        word('en', **entry)
        self.assertIn('plugin/de.json are missing or cannot be read', self.errors())
        word('de', failures={})
        self.assertIn('the failure code NO_ENTRY_FOR_THIS is not worded in every language', self.errors())
        word('de', failures={'NO_ENTRY_FOR_THIS': {'cause': 'x', 'fix': 'y'}})
        self.assertIn('has different placeholders in the languages of', self.errors())
        word('de', layout={}, **entry)
        self.assertIn('sets a layout of its own', self.errors())
        word('de', **entry)
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])

    def test_test_folders_follow_the_standard(self):  # R32
        (self.plugin / 'tests/regression').mkdir()
        self.assertIn('tests/regression is not a test folder', self.errors())
        (self.plugin / 'tests/regression').rmdir()
        nested = self.plugin / 'tests/unit/thing'
        nested.mkdir(parents=True)
        (nested / 'test_x.py').write_text('')
        self.assertIn('holds tests but no file __init__.py', self.errors())
        (self.plugin / 'tests/unit/__init__.py').write_text('')
        (nested / '__init__.py').write_text('')
        self.assertTrue(skill_verify.verify(self.plugin, 'plugin')['structure_valid'])

    def run_copy(self, *command):
        return subprocess.run(list(command), cwd=self.plugin, capture_output=True, text=True)

    def lock_standards(self):
        files = {}
        for relative in ['docs/standards/' + name for name in NAMES] + ['AGENTS.md']:
            digest = hashlib.sha256((self.plugin / relative).read_bytes()).hexdigest()
            files[relative] = {'source_hash': digest, 'local_hash': digest}
        lock = self.plugin / '.project/plugins/plugin-manager/skeleton.json'
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({'schema_version': 2, 'files': files}))

    def test_the_plugin_copy_of_the_verifier_finds_a_changed_standard_through_the_committed_lock(self):  # R33
        self.lock_standards()
        command = (sys.executable, '-B', 'scripts/verify/standards.py', '--source', '.', '--kind', 'plugin')
        self.assertEqual(0, self.run_copy(*command).returncode, self.run_copy(*command).stdout)
        standard = self.plugin / 'docs/standards/testing.md'
        standard.write_text(standard.read_text() + 'my own rule\n')
        result = self.run_copy(*command)
        self.assertEqual(1, result.returncode)
        self.assertIn('docs/standards/testing.md differs from the managed version', result.stdout)

    def test_the_manager_check_finds_a_changed_standard_in_a_repository_without_a_lock(self):  # R33
        standard = self.plugin / 'docs/standards/testing.md'
        standard.write_text(standard.read_text() + 'my own rule\n')
        copy = self.run_copy(sys.executable, '-B', 'scripts/verify/standards.py', '--source', '.', '--kind', 'plugin')
        self.assertEqual(0, copy.returncode, copy.stdout)  # no lock: the copy has no hash to compare with
        manager = subprocess.run([sys.executable, '-B', str(R / 'skills/_shared/scripts/standards_check.py'), '--source', str(self.plugin),
                                  '--kind', 'plugin'], capture_output=True, text=True)
        self.assertEqual(1, manager.returncode)
        self.assertIn('docs/standards/testing.md differs from the managed version', manager.stdout)

    def test_the_ci_of_a_new_plugin_runs_the_verifier(self):  # R33
        workflow = (self.plugin / '.github/workflows/dm-verify.yml').read_text()  # R44
        self.assertIn('run: python3 -B scripts/verify/standards.py --source .', workflow)

    def test_the_managed_pre_commit_hook_is_silent_when_valid_and_stops_with_the_findings_when_not(self):  # R33
        hook = self.plugin / 'githooks/pre-commit'
        self.assertTrue(os.access(hook, os.X_OK))
        good = self.run_copy('sh', 'githooks/pre-commit')
        self.assertEqual((0, '', ''), (good.returncode, good.stdout, good.stderr))
        (self.plugin / 'docs/standards/coding.md').unlink()
        bad = self.run_copy('sh', 'githooks/pre-commit')
        self.assertEqual(1, bad.returncode)
        self.assertIn('docs/standards/coding.md is missing or is a link', bad.stderr)

    def test_nothing_activates_the_hook_without_the_person(self):  # R33
        self.assertIn('git config core.hooksPath githooks', (self.plugin / 'Makefile').read_text())
        for path in (R / 'skills').rglob('*.py'):
            self.assertNotIn('core.hooksPath githooks', path.read_text(), path)

if __name__ == '__main__':
    unittest.main()

"""R55: one catalogue of questions in both languages; the flows use it and the skill pages show the same wording."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'skills/setup/scripts'))
sys.path.insert(0, str(ROOT / 'skills/_shared/scripts'))
from state import questions  # noqa: E402
from tests.support.bound import CTX  # noqa: E402

TEXTS = CTX.texts

PAGES = {'setup': ('kind', 'name', 'display_name', 'publisher', 'description', 'documentation_languages', 'license', 'copyright_year',
                   'rights_holder', 'marketplace', 'differs', 'template_gone'),
         'modify': ('run_setup', 'change', 'new_value'), 'docs': ('run_setup', 'documentation_languages'),
         'review': ('run_setup', 'review_cost', 'review_start', 'review_apply', 'review_tests')}


def read(relative):
    return (ROOT / relative).read_text(encoding='utf-8')


def fragments(question):
    """Every wording between the placeholders of the question itself, without the lead-in of a suggestion (ending in a colon) and the
    hint about free answers that follows the question."""
    asked = re.split(r'(?<=\?) ', question)[0]
    return [part.strip() for part in re.split(r'\{[a-z_]+\}', asked) if part.strip() and not part.strip().endswith(':')]


class QuestionCatalogue(unittest.TestCase):
    def test_both_languages_carry_the_same_questions_and_placeholders(self):
        german, english = questions.questions('de', TEXTS), questions.questions('en', TEXTS)
        self.assertEqual(set(german), set(english))
        for key in german:
            if key not in ('language', 'write'):
                self.assertEqual(len(german[key]['choices']), len(english[key]['choices']), key)
                self.assertEqual(re.findall(r'\{[a-z_]+\}', german[key]['question']), re.findall(r'\{[a-z_]+\}', english[key]['question']), key)

    def test_the_skill_pages_show_the_wording_that_is_asked(self):
        for language in ('de', 'en'):
            catalogue = questions.questions(language, TEXTS)
            for page, keys in PAGES.items():
                text = read('docs/%s/skills/%s.md' % (language, page))
                for key in keys:
                    with self.subTest(language=language, page=page, question=key):
                        for part in fragments(catalogue[key]['question']):
                            self.assertIn(part, text)

    def test_every_question_of_the_catalogue_is_named_by_a_skill_flow_or_reference_and_every_question_named_there_exists(self):
        texts = [path for pattern in ('skills/*/SKILL.md', 'skills/*/flows/*.md', 'skills/_shared/flows/*.md', 'skills/_shared/references/*.md')
                 for path in sorted(ROOT.glob(pattern))]
        combined = '\n'.join(path.read_text(encoding='utf-8') for path in texts)
        catalogue = set(questions.questions('en', TEXTS))
        for key in sorted(catalogue - {'write'}):  # `write` is the question of the whole write request, which the flows quote from the status answer
            with self.subTest(question=key):
                self.assertIn('`' + key + '`', combined)
        named = set(re.findall(r'(?:\b[Aa]sk|\bthe question) `([a-z_]+)`', combined))
        self.assertIn('review_cost', named)
        self.assertEqual(set(), named - catalogue)

    def test_the_language_flow_reads_the_catalogue_question_and_does_not_copy_it(self):
        flow = read('skills/setup/flows/language.md')
        self.assertIn('ask `language`', flow)
        self.assertIn('questions --target "<folder>"', flow)
        entry = questions.questions('en', TEXTS)['language']
        for part in (entry['question'], *entry['choices']):
            self.assertNotIn(part, flow)

    def test_the_gate_reads_the_run_setup_question_from_the_catalogue_and_does_not_copy_it(self):
        gate = read('skills/_shared/flows/gate.md')
        self.assertIn('`run_setup`', gate)
        self.assertIn('setup_state.py" questions --target', gate)
        for language in ('de', 'en'):
            entry = questions.questions(language, TEXTS)['run_setup']
            for part in (entry['question'], *entry['choices']):
                self.assertNotIn(part, gate)

    def test_the_fixed_language_question_names_exactly_the_files_the_language_command_writes(self):
        helper = str(ROOT / 'skills/setup/scripts/setup_state.py')
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, '-B', helper, 'language', '--target', directory, '--language', 'en'], capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            written = sorted(str(p.relative_to(directory)) for p in Path(directory).rglob('*') if p.is_file())
        self.assertEqual(['.gitignore', '.project/operator.json'], written)
        asked = questions.questions('en', TEXTS)['language']['question']
        for language_part in asked.split(' / '):
            for name in written:
                self.assertIn(name, language_part)

    def test_the_technical_details_question_stands_in_the_catalogue_and_the_reference_names_it(self):
        for language, question, choices in (('en', 'Show technical details?', ['Show technical details', 'No, thanks']),
                                            ('de', 'Technische Details anzeigen?', ['Technische Details anzeigen', 'Nein, danke'])):
            found = questions.questions(language, TEXTS)['technical_details']
            self.assertEqual((question, choices), (found['question'], found['choices']))
        self.assertIn('`technical_details`', read('skills/_shared/references/messages.md'))

    def test_the_command_answers_in_the_saved_language_and_writes_nothing(self):
        helper = str(ROOT / 'skills/setup/scripts/setup_state.py')
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / '.project').mkdir()
            (project / '.project/operator.json').write_text('{"schema_version": 1, "operator_language": "de"}')
            result = subprocess.run([sys.executable, '-B', helper, 'questions', '--target', directory, '--message-language', 'en'],
                                    capture_output=True, text=True)
            answer = json.loads(result.stdout)
            self.assertEqual((0, 'de', 'Wer ist der Herausgeber?'), (result.returncode, answer['language'], answer['questions']['publisher']['question']))
            self.assertEqual(['operator.json'], [p.name for p in (project / '.project').iterdir()])


if __name__ == '__main__':
    unittest.main()

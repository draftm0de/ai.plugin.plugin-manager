#!/usr/bin/env python3
"""Conventions check of a plugin (R32): command files, one message layout, a wording per failure code in every language and test folders. Read-only.
Usage: python3 -B scripts/verify/conventions.py --source <plugin>. Managed by the plugin manager: do not edit."""
import json
from pathlib import Path
import re
import sys
from common import outcome, run_command


LAYOUT_PHRASES = ('could not be completed' + ', because', 'was stopped' + ', because',  # written in two pieces: this file builds no message
                  'konnte nicht abgeschlossen werden' + ', weil', 'wurde abgebrochen' + ', weil')


TEST_FOLDERS = {'unit', 'integration', 'contracts', 'behavior', 'native', 'fixtures', 'support'}


MESSAGES = 'skills/_shared/messages'


LANGUAGES = ('de', 'en')


PLACEHOLDER = re.compile(r'\{[a-z_]+\}')


CODE_USE = re.compile(r"""(?:Failure|failure|OperatorLanguageError)\(\s*(['"])([A-Za-z0-9_]+)\1""")
CODE_USE_GROUP = 2  # the code is the second group of CODE_USE


FREE_TEXT_RAISE = re.compile(r"""raise\s+(?:ValueError|RuntimeError|OSError|Exception)\(\s*[fF]?['"]""")


CAUGHT_HERE = '# caught here'


CHECK_SCRIPTS = ('scripts', 'verify')  # consecutive path parts of a check script


def free_text_raises(root, texts):
    """The raises of a free text in runtime code: a person reaches a failure only with a code (coding.md, Failures). A
    raise that the same script catches and turns into a coded failure says so with `# caught here` on its line. The
    check scripts under scripts/verify/ (also their copies in the templates) report findings to developers and are not looked at;
    test code (a `tests` folder, also inside the templates) is no runtime code; the other shipped scripts, templates included, are."""
    found = []
    for path, text in texts.items():
        parts = path.relative_to(root).parts
        if CHECK_SCRIPTS in zip(parts, parts[1:]) or 'tests' in parts:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if FREE_TEXT_RAISE.search(line) and CAUGHT_HERE not in line:
                found.append(str(path.relative_to(root)) + ':' + str(number))
    return found


def wording(root, problems):
    """The failure codes with a wording in every language, read from base/ (managed) and plugin/ (own)."""
    found = {language: {} for language in LANGUAGES}
    for part in ('base', 'plugin'):
        folder = root / MESSAGES / part
        if not folder.is_dir():
            continue
        entries = {}
        for language in LANGUAGES:
            relative = MESSAGES + '/' + part + '/' + language + '.json'
            try:
                data = json.loads((root / relative).read_text(encoding='utf-8'))
                failures = data.get('failures', {})
                entries[language] = {code: [sorted(set(PLACEHOLDER.findall(entry.get(key, '')))) for key in ('cause', 'fix', 'after')]
                                     for code, entry in failures.items() if isinstance(entry['cause'], str) and isinstance(entry['fix'], str)}
                if len(entries[language]) != len(failures):
                    raise ValueError(relative)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                problems.append(relative + ' is missing or not readable as message texts (failures with cause and fix)')
                continue
            if part == 'plugin' and 'layout' in data:
                problems.append(relative + ' has a layout of its own (the layout is managed)')
            found[language].update(entries[language])
        if len(entries) == len(LANGUAGES):
            first, second = (entries[language] for language in LANGUAGES)
            for code in sorted(set(first) | set(second)):
                if code not in first or code not in second:
                    problems.append('failure code ' + code + ' is not worded in every language in ' + MESSAGES + '/' + part)
                elif first[code] != second[code]:
                    problems.append('failure code ' + code + ' has different placeholders per language in ' + MESSAGES + '/' + part)
    return set.intersection(*(set(entries) for entries in found.values()))


def conventions(root):
    """R32: what the standards fix mechanically, read from the files without running anything: a command file for
    every skill, the failure layout in one place, a wording per failure code in every language, no failure as free text and the test folders by type."""
    problems = []
    skills = sorted(path.parent.name for path in (root / 'skills').glob('*/SKILL.md'))
    for name in skills if len(skills) > 1 else ():  # a plugin with exactly one skill needs no command file
        if not (root / 'commands' / (name + '.md')).is_file():
            problems.append('skill ' + name + ' has no commands/' + name + '.md')
    sources = [path for path in sorted((root / 'skills').rglob('*.py')) if '__pycache__' not in path.parts and not path.is_symlink()]
    texts = {path: path.read_text(encoding='utf-8', errors='replace') for path in sources}
    for path, text in texts.items():
        if path.name != 'messages_base.py' and any(phrase in text for phrase in LAYOUT_PHRASES):
            problems.append(str(path.relative_to(root)) + ' builds a failure message itself (the layout lives in messages_base.py)')
    free = free_text_raises(root, texts)
    if free:
        problems.append('a failure is raised as free text instead of with a code (add a code, or mark a raise the same script catches with "' + CAUGHT_HERE + '"): ' + ', '.join(free))
    codes = sorted({found.group(CODE_USE_GROUP) for text in texts.values() for found in CODE_USE.finditer(text)})
    worded = wording(root, problems)
    missing = [code for code in codes if code not in worded]
    if missing:
        problems.append('failure codes without a wording: ' + ', '.join(missing))
    tests = root / 'tests'
    if tests.is_dir():
        for entry in sorted(tests.iterdir()):
            if entry.is_dir() and entry.name not in TEST_FOLDERS and entry.name != '__pycache__' and not entry.name.startswith('.'):
                problems.append('tests/' + entry.name + ' is not a test folder of the standard (unit, integration, contracts, behavior, native, fixtures, support)')
        for test in sorted(tests.rglob('test_*.py')):
            if '__pycache__' in test.parts:
                continue
            folder = test.parent
            while folder != root:
                if not (folder / '__init__.py').is_file():
                    problems.append(str(folder.relative_to(root)) + ' has test files but no __init__.py')
                    break
                folder = folder.parent
    if problems:
        raise ValueError('The plugin does not follow the standards: ' + '; '.join(sorted(set(problems))) + '. See docs/standards/.')


def add_arguments(parser):
    parser.add_argument('--source', type=Path, default=Path.cwd(), help='Project repository root')


def operate(args, language, out):
    result = outcome('conventions', args.source, conventions, args.texts, language)
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return not result['valid']


def main(argv=None):
    return run_command(__file__, argv, add_arguments, operate)


if __name__ == '__main__':
    sys.exit(main())

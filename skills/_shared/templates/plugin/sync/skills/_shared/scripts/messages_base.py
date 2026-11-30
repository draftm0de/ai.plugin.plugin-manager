"""Layout of failure messages and access to the message texts. Managed by the plugin manager, identical in every plugin.

This module is the only place that builds the layout of a failure message (standards/messages.md). The wording is data in
the folder skills/_shared/messages: base/<language>.json is managed, plugin/<language>.json and plugin/neutral.json belong
to the plugin. A plugin raises Failure with a code and facts and calls render_failure; it never builds the layout itself."""
import argparse
import json
from pathlib import Path
import sys

LANGUAGES = ('en', 'de')
DEFAULT_LANGUAGE = 'en'


class Failure(Exception):
    """A failure a person can reach: a catalogue code plus the facts of its wording."""

    def __init__(self, code, **facts):
        super().__init__(code)
        self.code = code
        self.facts = facts


def pick_language(tag):
    """The catalogue language of a language tag (de, en-GB, pt-BR); anything else falls back to English."""
    if isinstance(tag, str):
        primary = tag.split('-')[0].lower()
        if primary in LANGUAGES:
            return primary
    return DEFAULT_LANGUAGE


def plugin_name_from(entry_file):
    """The name of the running plugin from its plugin.json, found from the location of an entry file.
    A local Codex package holds only .codex-plugin/plugin.json.
    Allowed use of the file location (standards/coding.md): the name is never a constant."""
    for folder in Path(entry_file).resolve().parents:
        for relative in ('plugin.json', '.claude-plugin/plugin.json', '.codex-plugin/plugin.json'):
            path = folder / relative
            if path.is_file():
                try:
                    name = json.loads(path.read_text(encoding='utf-8')).get('name')
                except (OSError, ValueError, AttributeError):
                    name = None
                if isinstance(name, str) and name:
                    return name
    return None


LAYOUT_KEYS = ('failed', 'stopped', 'then', 'nothing', 'unsure')
# The one wording in code: used only when the text files themselves are missing or damaged.
EMERGENCY = ('The {action} action could not be completed, because the message texts of the plugin cannot be read. '
             'Whether anything was changed is not known.')
EMERGENCY_FIX = 'Please update or reinstall the plugin and open a new session.'


class TextsError(ValueError):
    """A text file is missing or has a format this version does not read."""


class Texts:
    """The message texts of one plugin: the context every message is built from. Without a folder it is the folder of
    this plugin (the default context); code callers, tests included, pass another one. Reads only."""

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder is not None else Path(__file__).resolve().parents[1] / 'messages'

    def _read(self, relative, required=True):
        path = self.folder / relative
        if not required and not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise TextsError(str(path)) from exc
        if not isinstance(data, dict):
            raise TextsError(str(path))
        return data

    def _own(self, language):
        data = self._read('plugin/' + pick_language(language) + '.json', required=(self.folder / 'plugin').is_dir())
        if 'layout' in data:  # the layout is managed
            raise TextsError(str(self.folder / 'plugin'))
        return data

    def layout(self, language):
        found = self._read('base/' + pick_language(language) + '.json').get('layout')
        if not isinstance(found, dict) or any(not isinstance(found.get(key), str) for key in LAYOUT_KEYS):
            raise TextsError('layout')
        return found

    def failures(self, language):
        """{code: entry}; an own entry replaces the base entry of the same code as a whole."""
        found = {}
        for data in (self._read('base/' + pick_language(language) + '.json'), self._own(language)):
            entries = data.get('failures', {})
            if not isinstance(entries, dict) or any(
                    not isinstance(entry, dict) or not isinstance(entry.get('cause'), str) or not isinstance(entry.get('fix'), str)
                    for entry in entries.values()):
                raise TextsError('failures')
            found.update(entries)
        return found

    def section(self, name, language):
        """Any other part of the plugin's own texts of one language."""
        data = self._own(language)
        if name not in data:
            raise TextsError(name)
        return data[name]

    def neutral(self, name, default=None):
        """A part of plugin/neutral.json: what is the same in every language, such as shell commands."""
        data = self._read('plugin/neutral.json', required=False)
        if name in data:
            return data[name]
        if default is None:
            raise TextsError(name)
        return default


def render_failure(texts, code, language, plugin, skill, changed=None, stopped=False, unsure=False, **facts):
    """The finished two-paragraph message from `texts`. A code without an entry is reported as not known.
    `changed` is the sentence about what was already changed; without it the message says that nothing was changed, or,
    with `unsure`, that this is not known. A code with commands in neutral.json ends its request with a colon, the
    commands stand in one code block and the remaining sentences follow it."""
    try:
        return _build(texts, code, pick_language(language), plugin, skill, changed, stopped, unsure, facts)
    except (TextsError, KeyError, IndexError, ValueError, TypeError, AttributeError):
        first = EMERGENCY.format(action=skill or 'language')
        again = ' Then call /{0}:{1} (in Codex: ${0}:{1}) again.'.format(plugin, skill) if plugin and skill else ''
        return first + '\n\n' + EMERGENCY_FIX + again


def _build(texts, code, language, plugin, skill, changed, stopped, unsure, facts):
    entries = texts.failures(language)
    if code not in entries:
        code, facts = 'UNKNOWN', {}
    layout, entry = texts.layout(language), entries[code]
    values = _Facts(dict(facts, plugin=plugin or '', skill=skill or ''))
    first = layout['stopped' if stopped else 'failed'].format(
        action=skill or 'language', cause=entry['cause'].format_map(values),
        changed=changed or layout['unsure' if unsure else 'nothing'])
    request = entry['fix'].format_map(values)
    rest = [entry['after'].format_map(values)] if entry.get('after') else []
    if plugin and skill:
        rest.append(layout['then'].format(plugin=plugin, skill=skill))
    commands = texts.neutral('commands', {}).get(code)
    if commands:
        block = '\n'.join(line.format_map(values) for line in commands)
        return '\n\n'.join([first, request + ':\n\n```bash\n' + block + '\n```'] + ([' '.join(rest)] if rest else []))
    return first + '\n\n' + ' '.join([request + '.'] + rest)


class _Facts(dict):
    def __missing__(self, key):
        return '{' + key + '}'


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Failure('ARGS_INVALID')


def language_in(argv):
    """The message language named by --language in an argument list, before the arguments are parsed."""
    for index, item in enumerate(argv[:-1]):
        if item == '--language':
            return pick_language(argv[index + 1])
    return DEFAULT_LANGUAGE


def run(skill, argv, plugin, out, err, configure, body, texts=None):
    """The command frame every skill script uses: parse the arguments (a bad call is ARGS_INVALID), run
    body(args, language, out) and print a failure as its finished message on `err`. Returns the exit status (0 or 1).
    Anything that is not a Failure is reported as not known; no raw error text or traceback reaches the person."""
    texts = texts or Texts()
    language = language_in(argv)
    try:
        parser = _Parser(prog=skill, add_help=False)
        parser.add_argument('--language')
        configure(parser)
        args = parser.parse_args(argv)
        language = pick_language(args.language)
        body(args, language, out)
        return 0
    except Failure as failure:
        code, facts = failure.code, failure.facts
    except Exception:
        code, facts = 'UNKNOWN', {}
    err.write(render_failure(texts, code, language, plugin, skill, **facts) + '\n')
    return 1


def main(argv=None, out=None, err=None, texts=None):
    """The finished "cause not known" message for a failure no script reported (a command of the host failed):
    python3 -B messages_base.py --skill <skill> [--language <tag>]. The model writes it unchanged."""
    argv = sys.argv[1:] if argv is None else argv
    texts = texts or Texts()
    out = out or sys.stdout
    err = err or sys.stderr
    plugin, language = plugin_name_from(__file__), language_in(argv)
    try:
        parser = _Parser(prog='messages_base', add_help=False)
        parser.add_argument('--skill', required=True)
        parser.add_argument('--language')
        args = parser.parse_args(argv)
    except Failure as failure:
        err.write(render_failure(texts, failure.code, language, plugin, None) + '\n')
        return 1
    language = pick_language(args.language)
    out.write(render_failure(texts, 'UNKNOWN', language, plugin, args.skill, unsure=True) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())

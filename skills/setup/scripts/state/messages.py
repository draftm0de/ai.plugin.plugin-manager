"""The Manager's failures and stops (R25, R26) and the texts of the write question (R50).

The wording is data in skills/_shared/messages (R30); the layout lives only in the managed
skills/_shared/scripts/messages_base.py (render_failure). The entry files put that folder on the import path. Every
function that builds wording takes one optional context (the texts and the name of the running plugin); without one the
default context of this plugin is created. No state, and no file
access except those texts and the optional operator language. A failure with a known code gets its wording, anything
else the "cause not known" wording; the raw error text is only returned as detail."""
import json
from pathlib import Path

import messages_base

LANGUAGES = messages_base.LANGUAGES
pick = messages_base.pick_language

# the actions of the person a message can name
ACTIONS = ('setup', 'docs', 'modify', 'verify', 'review')

# what a message can say was already changed; 'none' is the sentence of the layout
CHANGED = ('none', 'language')

# state-helper conflicts (Conflict.code) that are known causes; every other conflict is not known
FILE_CODES = ('no_decision', 'stale_decision')  # their {path} is the file, not the folder
# their {path} is the file or folder inside the selected folder that the conflict names, written in full
ENTRY_CODES = ('link_in_path', 'wrong_type', 'unreadable', 'identity_differs', 'already_configured', 'changed_meanwhile', 'content_differs',
               'product_format', 'lock_format')
# reached only by a wrong call
CALL_CODES = ('plugin_name', 'invalid_record', 'invalid_hash', 'unknown_path', 'invalid_decision')
CONFLICT_CODES = {'no_decision': 'no_decision', 'stale_decision': 'stale_decision', 'template_base': 'template_base', 'not_fresh': 'other_content', 'config_format': 'unsupported_format', 'not_configured': 'not_configured',
                  'lock_format': 'unsupported_format', 'product_format': 'unsupported_format', 'link_in_path': 'link_in_path',
                  'wrong_type': 'wrong_type', 'unreadable': 'unreadable', 'folder_missing': 'folder_missing',
                  'manager_target': 'manager_target', 'identity_differs': 'identity_differs', 'product_missing': 'identity_differs',
                  'already_configured': 'already_configured', 'association_missing': 'not_associated',
                  'language_differs': 'language_differs', 'changed_meanwhile': 'changed_meanwhile', 'content_differs': 'content_differs',
                  **dict.fromkeys(CALL_CODES, 'ARGS_INVALID')}


class MessageContext:
    """What a message is built from: the texts and the name of the running plugin. The default context reads both from the
    plugin this package belongs to (the name from its plugin.json); code callers, tests included, pass their own."""

    def __init__(self, texts=None, plugin=None):
        self.texts = texts or messages_base.Texts()
        self.plugin = plugin or messages_base.plugin_name_from(messages_base.__file__)


def write_request(entries, language=None, context=None):
    """The question naming every file that is about to be written; `entries` are (path, create|change|delete)."""
    if not entries:
        return None
    words = (context or MessageContext()).texts.section('write', pick(language))
    lines = ['* %s (%s)' % (path, words[action]) for path, action in sorted(entries)]
    return '\n\n'.join((words['ask'], '\n'.join(lines), words['may']))


def write_declined(language=None, context=None):
    context = context or MessageContext()
    return context.texts.section('write', pick(language))['declined'].format(plugin=context.plugin)


def write_result(updated=(), created=(), removed=(), language=None, context=None):
    """The files that were written, one list per kind of change; None when nothing was written."""
    words = (context or MessageContext()).texts.section('write', pick(language))
    blocks = [words[key] + '\n' + '\n'.join('- ' + path for path in sorted(paths))
              for key, paths in (('updated', updated), ('created', created), ('removed', removed)) if paths]
    return '\n\n'.join(blocks) or None


def gate_reason(next_state, language=None, context=None):
    """Why a writing skill stops (the {reason} of gate_closed)."""
    reasons = (context or MessageContext()).texts.section('gate_reasons', pick(language))
    return reasons.get(next_state, reasons['stop'])


class Failure(messages_base.Failure, ValueError):
    """A failure with a message code and the facts the wording needs. Still a ValueError for existing handlers."""

    def __init__(self, code, **facts):
        super().__init__(code, **{key: str(value) for key, value in facts.items()})

    def __str__(self):
        try:
            text = render_plain(self.code, self.facts)
        except (messages_base.TextsError, KeyError):
            text = self.code
        return text + (' [' + self.facts['detail'] + ']' if 'detail' in self.facts else '')


def saved_language(root):
    """The operator language saved in the folder when the catalogue has it, else None."""
    try:
        text = (Path(root) / '.project' / 'operator.json').read_text(encoding='utf-8')
        saved = json.loads(text).get('operator_language')
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    return saved if saved in LANGUAGES else None


def language_for(root, requested=None):
    """The requested language, else the operator language saved in the folder, else English (never guessed)."""
    return requested if requested in LANGUAGES else pick(saved_language(root))


def render_plain(code, facts, language='en', context=None):
    """Cause and fix in one line, for the text of the exception (not the message to the person)."""
    context = context or MessageContext()
    entry = context.texts.failures(language)[code]
    text = entry['cause'] + '; ' + entry['fix']
    commands = context.texts.neutral('commands', {}).get(code)
    if commands:
        text += ': ' + ', '.join('`%s`' % line for line in commands)
    return text.format_map(_Facts(dict(facts, plugin=context.plugin)))


class _Facts(dict):
    def __missing__(self, key):
        return '{' + key + '}'


def render(action, code, facts=None, language=None, changed=None, stopped=False, context=None):
    """The finished message in the managed layout. `changed` is one of CHANGED, or `unsure` for a known cause after a write; without it a known cause stopped before
    any write, and for a cause that is not known it is not known whether something changed."""
    context, lang, sentence = context or MessageContext(), pick(language), None
    if changed == 'language':
        try:
            sentence = context.texts.section('changed', lang)[changed]
        except (messages_base.TextsError, KeyError):
            pass  # render_failure reports unreadable texts
    return messages_base.render_failure(context.texts, code, lang, context.plugin, action, changed=sentence, stopped=stopped,
                                        unsure=changed == 'unsure' or (changed not in CHANGED and code == 'UNKNOWN'), **(facts or {}))


def gate_message(action, next_state, language=None, context=None):
    """The stop of a writing skill at a closed gate."""
    lang = pick(language)
    try:
        reason = gate_reason(next_state, lang, context)
    except (messages_base.TextsError, KeyError):
        reason = ''  # render_failure reports unreadable texts
    return render(action, 'gate_closed', {'reason': reason}, lang, changed='none', stopped=True, context=context)


def classify(error, folder=None):
    """Message code and facts of an error, or ('UNKNOWN', {}). Only coded failures are known causes."""
    code = getattr(error, 'code', None)
    if isinstance(error, Failure):
        return error.code, dict({'path': str(folder)} if folder else {}, **error.facts)
    if isinstance(code, str) and code.startswith('LANGUAGE_'):  # {path} is the file
        return code, {'path': str(Path(folder or '.') / getattr(error, 'path', '.'))}
    if code in ENTRY_CODES:
        entry = Path(folder or '.') / getattr(error, 'path', '.')
        return CONFLICT_CODES[code], {'path': str(entry)}
    if code in CONFLICT_CODES:
        own = folder if folder and code not in FILE_CODES else getattr(error, 'path', '.')
        return CONFLICT_CODES[code], {'path': str(own)}
    return 'UNKNOWN', {}


def explain(action, error, language=None, changed=None, folder=None, context=None):
    """Message and technical detail for any error. The detail is for the person only on request."""
    code, facts = classify(error, folder)
    return {'message': render(action, code, facts, language, changed, context=context),
            'known': code != 'UNKNOWN', 'code': code, 'detail': str(error)}

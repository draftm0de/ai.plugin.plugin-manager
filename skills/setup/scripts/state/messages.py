"""The Manager's stops (R25, R26), the language of a message and the texts of the write question (R50).

The wording is data in skills/_shared/messages (R30); the layout lives only in the managed
skills/_shared/scripts/messages_base.py (render_failure). The entry files put that folder on the import path. Every
function that builds wording takes the one context (the texts and the name of the running plugin) as a required
keyword `context`. No state, and no file access except those texts and the optional operator language. A failure is
raised as `Failure` with a code and facts where it happens and worded by the command frame (`messages_base.run`)."""
import json
from pathlib import Path

import messages_base
import runtime_context

LANGUAGES = messages_base.LANGUAGES
pick = messages_base.pick_language


def write_request(entries, language=None, *, context):
    """The question naming every file that is about to be written; `entries` are (path, create|change|delete)."""
    if not entries:
        return None
    words = context.texts.section('write', pick(language))
    lines = ['* %s (%s)' % (path, words[action]) for path, action in sorted(entries)]
    return '\n\n'.join((words['ask'], '\n'.join(lines), words['may']))


def write_declined(language=None, *, context, skill='setup'):
    return context.texts.section('write', pick(language))['declined'].format(plugin=context.plugin, skill=skill)


def write_result(updated=(), created=(), removed=(), language=None, *, context):
    """The files that were written, one list per kind of change; None when nothing was written."""
    words = context.texts.section('write', pick(language))
    blocks = [words[key] + '\n' + '\n'.join('- ' + path for path in sorted(paths))
              for key, paths in (('updated', updated), ('created', created), ('removed', removed)) if paths]
    return '\n\n'.join(blocks) or None


def gate_reason(next_state, language=None, *, context):
    """Why a writing skill stops (the {reason} of gate_closed)."""
    reasons = context.texts.section('gate_reasons', pick(language))
    return reasons.get(next_state, reasons['stop'])


Failure = runtime_context.Failure  # defined in the shared context module, so that shared code needs no setup package for it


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


def render(action, code, facts=None, language=None, changed=None, stopped=False, *, context):
    """The finished message in the managed layout. `changed` is `none`, `unsure` or a key of the section `changed` of the texts
    (`language`); without it a known cause says that nothing was changed and a cause that is not known that this is not known."""
    facts = dict(facts or {}, **({'stopped': True} if stopped else {}))
    return messages_base.failure_message(context.texts, Failure(code, **facts), pick(language), context.plugin, action, changed)


def gate_message(action, next_state, language=None, *, context):
    """The stop of a writing skill at a closed gate."""
    lang = pick(language)
    try:
        reason = gate_reason(next_state, lang, context=context)
    except (messages_base.TextsError, KeyError):
        reason = ''  # render_failure reports unreadable texts
    return render(action, 'gate_closed', {'reason': reason}, lang, changed='none', stopped=True, context=context)

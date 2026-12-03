#!/usr/bin/env python3
"""What the checks in scripts/verify/ share: reading repository files without following symlinks or running code. Managed by the plugin manager: do not edit."""
import json
from pathlib import Path
import re
import sys

NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')

def strict_json(text):
    """Reject ambiguous or non-round-trippable JSON before planning writes."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON field: ' + key)
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError('Invalid JSON numeric constant: ' + value)
    def finite_number(value):
        import math
        from decimal import Decimal
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('Invalid JSON numeric constant: ' + value)
        if Decimal(value) != Decimal(str(number)):
            raise ValueError('Unsupported JSON numeric precision: ' + value)
        return number
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_constant, parse_float=finite_number)


def safe(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise ValueError('Expected a repository-relative path')
    path = root
    for part in Path(relative).parts:
        path /= part
        if path.is_symlink():
            raise ValueError('Symlink is not a verified source: ' + relative)
    return path


def read(root, relative):
    data = strict_json(safe(root, relative).read_text())
    if not isinstance(data, dict):
        raise ValueError(relative + ' must contain a JSON object')
    return data


def skeleton_marker(text, python=False):
    marker = '<!-- plugin-skeleton: unimplemented -->'
    if python:
        import io, tokenize
        try:
            return next((t.start[0] for t in tokenize.generate_tokens(io.StringIO(text).readline)
                         if t.type == tokenize.COMMENT and t.string.lstrip('#').strip() == marker), None)
        except (tokenize.TokenError, IndentationError):
            return None
    fence = None
    for line_number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        match = re.match(r'^(`{3,}|~{3,})', stripped)
        if match:
            token = match.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not stripped[len(token):].strip():
                fence = None
            continue
        if fence is None and line == line.lstrip() and stripped == marker:
            return line_number
    return None


def failure(code, **facts):
    """A failure with a message code (messages.md); still a ValueError for callers that catch one. messages_base is on sys.path
    when this runs: the importing script or run_command put it there."""
    import messages_base
    return type('Failure', (messages_base.Failure, ValueError), {})(code, **facts)


def kind_of(root, kind='auto'):
    """The checked kind of the repository root; ambiguous or mismatching roots are refused with a coded failure, which
    the command frame prints as the finished message: call it before a check that turns errors into findings."""
    if not root.is_dir():
        raise failure('REPOSITORY_FOLDER_MISSING', path=str(root))
    has_plugin = (root/'plugin.json').is_file()
    has_marketplace = (root/'marketplace.json').is_file()
    if kind == 'auto':
        if has_plugin == has_marketplace:
            raise failure('KIND_NOT_CLEAR', path=str(root))
        return 'plugin' if has_plugin else 'marketplace'
    if kind == 'plugin' and not has_plugin:
        raise failure('KIND_NOT_PLUGIN', path=str(root))
    if kind == 'marketplace' and not has_marketplace:
        raise failure('KIND_NOT_MARKETPLACE', path=str(root))
    return kind


def finding(error, texts, language='en'):
    """The finding of a check for an error: a coded failure as its finished message in the message language when the texts
    are given (the command frame gives them), anything else as it is."""
    if texts is None or not hasattr(error, 'code'):
        return str(error)
    import messages_base
    return messages_base.failure_message(texts, error, language, None, 'verify')


def outcome(check, source, run, texts, language='en'):
    """One check as a result: what `run(root)` returns, or its findings."""
    root = Path(source).expanduser().resolve()
    try:
        return dict(run(root) or {}, valid=True, check=check, source=str(root), target_code_executed=False)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
        return {'valid': False, 'check': check, 'source': str(root), 'errors': [finding(exc, texts, language)], 'target_code_executed': False}


def run_command(entry_file, argv, configure, operate):
    """The command frame of a check script: a bad call or an unforeseen failure ends as the finished message of the standard
    (messages_base.run, exit 1); a check that finds problems stays a result with exit 1. `entry_file` is the `__file__` of the
    entry script, which is the only place that reads it. The shared scripts lie beside this folder in the Manager's own
    runtime (then the plugin of the skill is named in the message) and below the repository root in a repository's copy
    (scripts/verify, no skill to call). `operate(args, language, out)` (the message language of the call, else English) returns true when the check found problems."""
    folder = Path(entry_file).resolve().parent
    own = (folder.parent / 'messages_base.py').is_file()
    scripts = folder.parent if own else folder.parents[1] / 'skills/_shared/scripts'
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import messages_base
    plugin = messages_base.plugin_name_from(entry_file) if own else None
    texts = messages_base.Texts(scripts.parent / 'messages')

    def body(args, language, out):
        args.texts = texts  # the checks word a coded failure of the call as a finding
        return operate(args, language, out)
    return messages_base.run('verify', sys.argv[1:] if argv is None else argv, plugin, sys.stdout, sys.stderr, configure,
                             body, texts)

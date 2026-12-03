#!/usr/bin/env python3
"""Build the hash files of sync templates (R16): skills/<skill>/manifests/<kind>.sync.json from templates/<kind>/sync/,
keeping the `removed` entries. A plugin without such templates has nothing to build. Managed by the plugin manager: do not edit."""
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / 'verify'))
from common import failure, finding, run_command  # noqa: E402
from hashes import kinds, read_sync, render, scan  # noqa: E402


def build(root):
    """Writes the hash files; returns the failures that stopped a kind (a failure of a file stays a failure, nothing is guessed)
    and the paths written."""
    problems, written = [], []
    for base, name in kinds(root):
        sync_path = base / 'manifests' / f'{name}.sync.json'
        label = sync_path.relative_to(root).as_posix()
        old, errors = read_sync(sync_path)
        removed = old['removed'] if old else []
        if errors:
            problems += errors
            continue
        files, scan_problems = scan(base / 'templates' / name / 'sync')
        problems += [failure(item.code, **dict(item.facts, path=str(sync_path))) for item in scan_problems]
        both = sorted(set(files) & set(removed))
        if both:
            problems.append(failure('SYNC_LISTED_AND_REMOVED', path=str(sync_path), files=', '.join(both)))
        if scan_problems or both:
            continue
        text = render(files, removed)
        if not sync_path.exists() or sync_path.read_text(encoding='utf-8') != text:
            sync_path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(prefix='.sync-', dir=sync_path.parent)
            with os.fdopen(descriptor, 'w', encoding='utf-8', newline='') as handle:
                handle.write(text)
            os.replace(temporary, sync_path)
            written.append(label)
    return problems, written


def add_arguments(parser):
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1], help='Plugin root (default: this repository)')


def notice(texts, language, name, **facts):
    """A sentence of the section `notices` of the managed base texts, in the language of the call."""
    from messages_base import pick_language
    data = json.loads((texts.folder / 'base' / (pick_language(language) + '.json')).read_text(encoding='utf-8'))
    return data['notices'][name].format(**facts)


def operate(args, language, out):
    problems, written = build(args.source.resolve())
    for label in written:
        out.write(notice(args.texts, language, 'hashes_written', path=label) + '\n')
    for problem in problems:
        sys.stderr.write(finding(problem, args.texts, language) + '\n\n')
    return bool(problems)


def main(argv=None):
    # the command frame and the texts are located from the check scripts beside this one
    return run_command(Path(__file__).resolve().parent / 'verify' / 'hashes.py', argv, add_arguments, operate)


if __name__ == '__main__':
    sys.exit(main())

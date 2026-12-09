#!/usr/bin/env python3
"""The set of a review of the changes (R66): which files, requirements and texts changed since the base state of the
newest stored report, and whether the whole repository has to be checked instead.

Reads only: Git and the files of the reviewed repository, the stored reports through `review_report.py` and the lock of the
synced files. It writes nothing and runs no code of the target. The answer is JSON on stdout: `mode` (`delta` or `full`),
`head`, `base`, `full_base`, `delta` (`files`, `requirements`, `standards_only`, `hashes`; null for a full check) and
`escalation` (the reasons of a full check).
Usage: python3 -B review_delta.py delta --target <repository> [--full]"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the entry file locates its own scripts folder
import messages_base  # noqa: E402
from messages_base import Failure  # noqa: E402
from runtime_context import resolve  # noqa: E402
import review_report  # noqa: E402

SKIPPED_PARTS = ('.git', '.project', '.idea', '__pycache__')
# Files that carry the rules of the review itself: a change in one of them makes a check of everything necessary.
REVIEW_RULES = ('skills/review/SKILL.md', 'skills/_shared/references/scope-review.md', 'skills/_shared/scripts/review_report.py',
                'skills/_shared/scripts/review_delta.py', 'skills/setup/scripts/state/questions.py')
REVIEW_MESSAGES = ('skills/_shared/messages/plugin/de.json', 'skills/_shared/messages/plugin/en.json')
# The reasons of a full check, in the order they are named; the words of each stand in `review_report` of the message files.
REASONS = ('full_requested', 'no_git', 'no_report', 'base_missing', 'base_unreachable', 'standards_changed', 'agents_changed',
           'managed_changed', 'review_rules_changed')
HEADING = re.compile(r'^## (R[0-9]+):', re.M)


def git(root, *args):
    """The output of one Git call in the repository as bytes; None when Git is missing, the folder is no repository or the
    call fails."""
    try:
        done = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(root), *args], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def reachable(root, commit):
    return isinstance(commit, str) and bool(commit) and git(root, 'cat-file', '-e', commit + '^{commit}') is not None


def public(path):
    return not any(part in SKIPPED_PARTS for part in Path(path).parts)


def changed_files(root, base):
    """The files that differ between the base commit and the working tree (new, changed, removed, renamed) and the files
    Git does not track yet and does not ignore: (set of paths, list of renames as (old, new)). None without a Git answer."""
    listed = git(root, 'diff', '--name-status', '-z', '-M', base)
    untracked = git(root, 'ls-files', '-z', '--others', '--exclude-standard')
    if listed is None or untracked is None:
        return None
    tokens = listed.decode('utf-8', 'replace').split('\0')
    files, renames, index = set(), [], 0
    while index < len(tokens) and tokens[index]:
        status = tokens[index]
        if status[0] in 'RC':
            old, new = tokens[index + 1], tokens[index + 2]
            files.update((old, new))
            if status[0] == 'R':
                renames.append((old, new))
            index += 3
        else:
            files.add(tokens[index + 1])
            index += 2
    files.update(name for name in untracked.decode('utf-8', 'replace').split('\0') if name)
    return {name for name in files if public(name)}, sorted(renames)


def requirements_of(text):
    """The requirements of a SCOPE.md text: id -> (hash of the section, set of the files its `Source:` and `Test:` lines
    name)."""
    found = {}
    marks = list(HEADING.finditer(text))
    for position, mark in enumerate(marks):
        end = marks[position + 1].start() if position + 1 < len(marks) else len(text)
        body = text[mark.end():end]
        pointers = {line.split(':', 1)[1].strip() for line in body.split('\n') if line.startswith(('Source:', 'Test:'))}
        found[mark.group(1)] = (hashlib.sha256(body.strip().encode('utf-8')).hexdigest(), {name for name in pointers if name})
    return found


def scope_at(root, base):
    """The requirements in the working tree and at the base state."""
    path = Path(root) / 'SCOPE.md'
    try:
        now = path.read_text(encoding='utf-8') if path.is_file() and not path.is_symlink() else ''
    except (OSError, UnicodeDecodeError):
        now = ''
    before = git(root, 'show', base + ':SCOPE.md')
    return requirements_of(now), requirements_of(before.decode('utf-8', 'replace') if before is not None else '')


def file_hash(root, name):
    path = Path(root) / name
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() and not path.is_symlink() else None
    except OSError:
        return None


def lock_path(ctx):
    """The lock of the synced files, relative to the reviewed repository: it lies under the name of the running plugin."""
    return Path('.project/plugins') / ctx.plugin / 'skeleton.json'


def synced_paths(root, ctx):
    """The paths the lock of the synced files records; empty when there is no lock or it cannot be read."""
    path = Path(root) / lock_path(ctx)
    try:
        data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() and not path.is_symlink() else {}
        files = data.get('files') if isinstance(data, dict) else None
        return set(files) if isinstance(files, dict) else set()
    except (OSError, ValueError):
        return set()


def review_texts(root, base):
    """The section `review_report` and the failures `review_*` of a message file: (section, failures) or None."""
    def read(text):
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            return None
        return (data.get('review_report'), {key: value for key, value in (data.get('failures') or {}).items() if key.startswith('review_')})
    out = {}
    for name in REVIEW_MESSAGES:
        before = git(root, 'show', base + ':' + name)
        path = Path(root) / name
        try:
            now = path.read_text(encoding='utf-8') if path.is_file() and not path.is_symlink() else None
        except (OSError, UnicodeDecodeError):
            now = None
        out[name] = (read(before.decode('utf-8', 'replace')) if before is not None else None, read(now) if now is not None else None)
    return out


def escalation_reasons(root, base, files, forced, ctx):
    """The mechanical reasons for a check of the whole repository, in a fixed order."""
    reasons = ['full_requested'] if forced else []
    synced = synced_paths(root, ctx)
    if any(name.startswith('docs/standards/') for name in files):
        reasons.append('standards_changed')
    if 'AGENTS.md' in files:
        reasons.append('agents_changed')
    if any(name in synced or '/templates/' in name and '/sync/' in name for name in files):
        reasons.append('managed_changed')
    rules = any(name in REVIEW_RULES for name in files)
    for name, (before, now) in review_texts(root, base).items():
        if name in files and before != now:
            rules = True
    if rules:
        reasons.append('review_rules_changed')
    return reasons


def delta(root, forced, ctx):
    """The answer of one call: see the module text."""
    root = Path(root)
    if not root.is_dir():
        raise Failure('review_delta_target_invalid', path=root)
    head = git(root, 'rev-parse', 'HEAD')
    head = head.decode('utf-8').strip() if head else None
    if head is None:
        return answer('full', None, None, None, None, ['full_requested'] * forced + ['no_git'])
    names = review_report.reports(root)
    if not names:
        return answer('full', head, None, None, None, ['full_requested'] * forced + ['no_report'])
    newest = review_report.load(root / review_report.FOLDER / names[-1])
    base, full_base = newest.get('commit'), newest.get('full_base')
    if not isinstance(base, str) or not isinstance(full_base, str):
        return answer('full', head, None, None, None, ['full_requested'] * forced + ['base_missing'])
    if not reachable(root, base) or not reachable(root, full_base):
        return answer('full', head, None, None, None, ['full_requested'] * forced + ['base_unreachable'])
    found = changed_files(root, base)
    if found is None:
        return answer('full', head, None, None, None, ['full_requested'] * forced + ['no_git'])
    files, renames = found
    reasons = escalation_reasons(root, base, files, forced, ctx)
    if reasons:
        return answer('full', head, None, None, None, reasons)
    now, before = scope_at(root, base)
    stale = [finding for finding in review_report.carried(root)['carried'] + review_report.refuted(root)['refuted'] if finding['stale']]
    for finding in stale:  # a finding whose cited file changed since its report is judged anew
        files.update(place['path'] for place in finding['evidence'] if public(place['path']))
    ids = set()
    for identifier in set(now) | set(before):
        if now.get(identifier, (None, set()))[0] != before.get(identifier, (None, set()))[0]:
            ids.add(identifier)  # the section is new, removed or changed
        elif files & (now.get(identifier, (None, set()))[1] | before.get(identifier, (None, set()))[1]):
            ids.add(identifier)
    ids.update(requirement for finding in stale for requirement in finding['requirements'] if requirement in now)
    pointed = set().union(*[entry[1] for entry in list(now.values()) + list(before.values())]) if now or before else set()
    unlisted = sorted(name for name in files if name != 'SCOPE.md' and name not in pointed)
    for identifier in ids:  # the files an included requirement names belong to the set as well
        files.update(name for name in now.get(identifier, (None, set()))[1]
                     if public(name) and (root / name).is_file() and not (root / name).is_symlink())
    hashes = {name: digest for name in sorted(files) for digest in [file_hash(root, name)] if digest is not None}
    return answer('delta', head, base, full_base,
                  {'files': sorted(files), 'requirements': sorted(ids, key=lambda value: int(value[1:])),
                   'standards_only': unlisted, 'hashes': hashes}, [])


def answer(mode, head, base, full_base, delta_set, escalation):
    return {'mode': mode, 'head': head, 'base': base, 'full_base': head if mode == 'full' else full_base,
            'delta': delta_set, 'escalation': escalation}


def add_arguments(parser):
    commands = parser.add_subparsers(dest='command', required=True)
    sub = commands.add_parser('delta')
    sub.add_argument('--target', type=Path, required=True, help='The reviewed repository')
    sub.add_argument('--full', action='store_true', help='Check the whole repository, as the person asked')


def operate(args, language, out, *, ctx):
    args.changed = 'none'  # the command only reads
    out.write(json.dumps(delta(args.target, args.full, ctx), ensure_ascii=False, indent=2) + '\n')
    return False


def main(argv, ctx):
    return messages_base.run('review', argv, ctx.plugin, sys.stdout, sys.stderr, add_arguments,
                             lambda args, language, out: operate(args, language, out, ctx=ctx), ctx.texts,
                             saved_language=lambda args: messages_base.saved_language_in(args.target))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], resolve(__file__)))

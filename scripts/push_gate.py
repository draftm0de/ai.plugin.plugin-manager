#!/usr/bin/env python3
"""Gate of the pre-push hook (R67): stops a push whose pushed state is not covered by a stored review, has confirmed findings
in the pushed files or fails the checks of the repository. The hook passes the lines Git gives it on stdin.

The pushed state is exported from Git (the commit about to be pushed), never taken from the working copy; a rule for exporting files (`export-ignore`, `export-subst`) stops the push, because the export would differ from the commit. Reads only: Git, the
stored reports in `.project/review/` and the checks; it writes nothing into the repository, starts no model and runs no tests.
A failure is the finished message of the standard (messages_base.run). Usage, called by githooks/pre-push:
python3 -B scripts/push_gate.py --remote <name or address> < <lines of the hook>. Managed by the plugin manager: do not edit."""
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/_shared/scripts'))  # the entry file locates the shared scripts
import messages_base  # noqa: E402
import operator_language  # noqa: E402

CHECKS = ('structure', 'standards', 'conventions', 'docs', 'hashes')  # scripts/verify/<name>.py, the same as pre-commit and CI
REPORTS = Path('.project/review')
REPORT_NAME = re.compile(r'^[0-9]{8}T[0-9]{6}Z\.json$')
SCHEMA_VERSION = 2
MODES = ('full', 'delta')


class Context:
    """root: the repository; texts: the message texts; plugin: the name of the plugin (read from plugin.json). Required, no default."""

    def __init__(self, root, texts, plugin):
        self.root = Path(root)
        self.texts = texts
        self.plugin = plugin


def resolve(entry_file):
    """The context of one call, from the location of the entry file: the only place that reads `__file__`."""
    root = Path(entry_file).resolve().parents[1]
    return Context(root, messages_base.Texts(root / 'skills/_shared/messages'), messages_base.plugin_name_from(entry_file))


def failure(code, **facts):
    """A deliberate stop of the push: the message says "was stopped"."""
    return messages_base.Failure(code, stopped=True, **facts)


def git(ctx, *args, text=True):
    """The output of one Git call in the repository; a failure is PUSH_GIT_FAILED."""
    try:
        done = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(ctx.root), *args], capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        raise failure('PUSH_GIT_FAILED') from None
    if done.returncode != 0:
        raise failure('PUSH_GIT_FAILED')
    return done.stdout.decode('utf-8', 'replace') if text else done.stdout


def git_ok(ctx, *args):
    """The output of a Git call, or None when it does not succeed (for a question whose answer may be no)."""
    try:
        done = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(ctx.root), *args], capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode('utf-8', 'replace').strip() if done.returncode == 0 else None


def parse_refs(lines):
    """[(local sha, remote sha)] of the refs to push from the lines of the hook (`<local ref> <local sha> <remote ref> <remote sha>`);
    a deletion (local sha all zeros) has nothing to check. A malformed line is PUSH_INPUT_INVALID."""
    found = []
    for line in lines:
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 4 or not all(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', part) for part in parts[1::2]):
            raise failure('PUSH_INPUT_INVALID')
        if set(parts[1]) != {'0'}:
            found.append((parts[1], parts[3]))
    return found


def commit_of(ctx, sha):
    """The commit a pushed object leads to (a tag leads to its commit), or None when it is no commit."""
    return git_ok(ctx, 'rev-parse', '--verify', '--quiet', sha + '^{commit}')


def range_arguments(ctx, remote, commit, remote_sha):
    """The revision arguments of what is new: `remote..local`; for a new branch (or a remote state not known here) everything
    that no remote-tracking branch of the remote has."""
    if set(remote_sha) != {'0'} and git_ok(ctx, 'cat-file', '-e', remote_sha + '^{commit}') is not None:
        return [remote_sha + '..' + commit]
    return [commit, '--not', '--remotes=' + remote]


def pushed_files(ctx, arguments):
    """The files changed by the commits of the range (every file a merge brings counts), as a set of paths."""
    output = git(ctx, 'log', '--no-renames', '-m', '--name-only', '-z', '--format=', *arguments)
    return {name for name in output.split('\0') if name}


EXPORT_ATTRIBUTES = ('export-ignore', 'export-subst')


def has_export_attribute(text):
    """True when a `.gitattributes` text sets, unsets or gives a value to `export-ignore` or `export-subst` (any pattern, any
    form, also in a macro line). Fail-closed: every token after the pattern counts."""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('"') and line.find('"', 1) > 0:
            rest = line[line.find('"', 1) + 1:]
        else:
            rest = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ''
        if any(token.lstrip('-!').split('=')[0] in EXPORT_ATTRIBUTES for token in rest.split()):
            return True
    return False


def export_attributes(ctx, commit):
    """The path of the first attributes file of the pushed commit (or of this clone, `info/attributes`) that sets a rule for
    exporting files, else None. `git archive` would apply such a rule and the checked state would differ from the pushed one."""
    names = git(ctx, 'ls-tree', '-r', '--name-only', '-z', commit).split('\0')
    for name in sorted(item for item in names if item.rsplit('/', 1)[-1] == '.gitattributes'):
        if has_export_attribute(git(ctx, 'show', commit + ':' + name)):
            return name
    local = git_ok(ctx, 'rev-parse', '--git-path', 'info/attributes')
    if local:
        path = Path(local) if Path(local).is_absolute() else ctx.root / local
        try:
            if path.is_file() and has_export_attribute(path.read_text(encoding='utf-8', errors='replace')):
                return str(path)
        except OSError:
            raise failure('PUSH_GIT_FAILED') from None
    return None


def safe_member(member):
    parts = Path(member.name).parts
    return not Path(member.name).is_absolute() and '..' not in parts and (member.isfile() or member.isdir())


def export(ctx, commit, folder):
    """The files of the commit below `folder`, as `git archive` gives them. Only plain files and folders are written."""
    try:
        done = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(ctx.root), 'archive', '--format=tar', commit],
                              capture_output=True, timeout=300)
        if done.returncode != 0:
            raise failure('PUSH_GIT_FAILED')
        with tarfile.open(fileobj=io.BytesIO(done.stdout), mode='r:') as archive:
            for member in archive:
                if member.name == 'pax_global_header':
                    continue
                if not safe_member(member):
                    continue  # links and special files are not part of the checked state
                target = Path(folder) / member.name
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.extractfile(member).read())
                    target.chmod(member.mode & 0o777)
    except (OSError, tarfile.TarError, subprocess.SubprocessError):
        raise failure('PUSH_GIT_FAILED') from None


def run_checks(ctx, folder):
    """Run the checks of the repository against the exported state: the scripts of this checkout with `--source <export>`, and
    the metadata check of the exported state itself. Stops with PUSH_CHECKS_FAILED at the first one that does not pass."""
    calls = [[sys.executable, '-B', str(ctx.root / 'scripts/verify' / (name + '.py')), '--source', str(folder)] for name in CHECKS]
    calls.append([sys.executable, '-B', str(Path(folder) / 'scripts/plugin.py'), 'check'])
    for call in calls:
        if not Path(call[2]).is_file():
            raise failure('PUSH_CHECKS_FAILED')
        try:
            done = subprocess.run(call, cwd=folder, capture_output=True, timeout=600)
        except (OSError, subprocess.SubprocessError):
            raise failure('PUSH_CHECKS_FAILED') from None
        if done.returncode != 0:
            raise failure('PUSH_CHECKS_FAILED')


def load_reports(ctx):
    """[(name, report)] of the stored reports, oldest first. Only the current format is read; a report of another format is
    refused with its path (PUSH_REPORT_UNSUPPORTED). A file with another name is foreign and ignored."""
    folder = ctx.root / REPORTS
    if folder.is_symlink() or not folder.is_dir():
        return []
    found = []
    for entry in sorted(folder.iterdir(), key=lambda item: item.name):
        if not REPORT_NAME.match(entry.name) or not entry.is_file() or entry.is_symlink():
            continue
        try:
            data = json.loads(entry.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            data = None
        if (not isinstance(data, dict) or data.get('schema_version') != SCHEMA_VERSION or data.get('mode') not in MODES
                or not isinstance(data.get('findings'), list)):
            raise failure('PUSH_REPORT_UNSUPPORTED', path=entry)
        found.append((entry.name, data))
    return found


def tree_of(ctx, commit):
    return git_ok(ctx, 'rev-parse', '--verify', '--quiet', commit + '^{tree}') if isinstance(commit, str) and commit else None


def file_hash(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() and not path.is_symlink() else None
    except OSError:
        return None


def chain_valid(ctx, reports, index):
    """A report of the changes rests on a chain: its `base` is the commit of an older report, which rests on its own, down to the
    full report whose commit is the `full_base` of every report on the way. Every report is used once, older ones only."""
    report = reports[index][1]
    full_base = report.get('full_base')
    seen = set()
    while report['mode'] == 'delta':
        base = report.get('base')
        older = [position for position in range(index) if position not in seen and reports[position][1].get('commit') == base]
        if not isinstance(base, str) or not base or report.get('full_base') != full_base or not older:
            return False
        index = older[-1]
        seen.add(index)
        report = reports[index][1]
    return report.get('commit') == full_base and report.get('base') is None


def delta_matches(report, folder):
    """The changed files a report of the changes reviewed are the ones that are pushed (no uncommitted change went into the review)."""
    delta = report.get('delta')
    if not isinstance(delta, dict) or not isinstance(delta.get('files'), list) or not isinstance(delta.get('hashes'), dict):
        return False
    return all(delta['hashes'].get(name) == file_hash(Path(folder) / name) for name in delta['files'] if isinstance(name, str))


def covering(ctx, reports, commit, folder):
    """The newest stored report that covers the pushed commit: a full report whose commit has the same tree, or a report of the
    changes with the same tree, an unbroken chain down to a full report and the pushed content of its changed files."""
    tree = tree_of(ctx, commit)
    if tree is None:
        return None
    for index in range(len(reports) - 1, -1, -1):
        report = reports[index][1]
        if tree_of(ctx, report.get('commit')) != tree:
            continue
        if report['mode'] == 'full' and report.get('base') is None and report.get('full_base') == report.get('commit'):
            return reports[index]
        if report['mode'] == 'delta' and chain_valid(ctx, reports, index) and delta_matches(report, folder):
            return reports[index]
    return None


def newest_findings(reports):
    """The newest state of every finding number over all stored reports."""
    state = {}
    for _, report in reports:
        for item in report['findings']:
            if isinstance(item, dict) and isinstance(item.get('id'), str):
                state[item['id']] = item
    return state


def cited(item):
    return [place.get('path') for place in item.get('evidence') or [] if isinstance(place, dict) and isinstance(place.get('path'), str)]


def in_push(item, files):
    """A finding belongs to the push when it cites a pushed file; one that cites no file cannot be placed and belongs to it."""
    paths = cited(item)
    return not paths or any(path in files for path in paths)


def findings_of(reports, files, status):
    return sorted((item['id'] for item in newest_findings(reports).values() if item.get('status') == status and in_push(item, files)),
                  key=lambda value: [int(part) if part.isdigit() else 0 for part in value.split('.')])


def notice(ctx, language, name, **facts):
    """A text of the section `notices` of the managed base texts, in the language."""
    data = json.loads((ctx.texts.folder / 'base' / (messages_base.pick_language(language) + '.json')).read_text(encoding='utf-8'))
    return data['notices'][name].format(**facts)


def gate(ctx, remote, lines, language, out, err):
    """The whole gate for the refs the hook was given. Returns normally when the push may go on."""
    refs = parse_refs(lines)
    done = set()
    for local, remote_sha in refs:
        commit = commit_of(ctx, local)
        if commit is None or commit in done:
            continue
        done.add(commit)
        arguments = range_arguments(ctx, remote, commit, remote_sha)
        if not git(ctx, 'rev-list', '--max-count=1', *arguments).strip():
            continue  # nothing new is pushed with this ref
        files = pushed_files(ctx, arguments)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / 'pushed'
            folder.mkdir()
            found = export_attributes(ctx, commit)
            if found:
                raise failure('PUSH_EXPORT_ATTRIBUTES', path=found)
            export(ctx, commit, folder)
            run_checks(ctx, folder)
            reports = load_reports(ctx)
            if not reports:
                raise failure('PUSH_REVIEW_MISSING', path=ctx.root / REPORTS)
            if covering(ctx, reports, commit, folder) is None:
                raise failure('PUSH_REVIEW_NOT_COVERING', commit=commit[:12])
        confirmed = findings_of(reports, files, 'confirmed')
        if confirmed:
            raise failure('PUSH_FINDING_CONFIRMED', findings=', '.join(confirmed))
        pending = findings_of(reports, files, 'open')
        if pending:
            err.write(notice(ctx, language, 'push_open', findings=', '.join(pending)) + '\n')


def add_arguments(parser):
    parser.add_argument('--remote', default='', help='Name or address of the remote, as Git passes it to the hook')


def main(argv, ctx, stdin, out, err):
    def saved(args):
        return operator_language.preference(ctx.root)['operator_language']

    def operate(args, language, output):
        gate(ctx, args.remote, stdin.read().splitlines(), language, output, err)

    return messages_base.run('push', argv, None, out, err, add_arguments, operate, ctx.texts, saved)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], resolve(__file__), sys.stdin, sys.stdout, sys.stderr))

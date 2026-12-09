#!/usr/bin/env python3
"""Stored reports of the review skill (R65): save a report below `.project/review/` of the reviewed repository, show it,
change the status of a finding, list the refuted findings that are still valid and the findings to carry over, and render it
as Markdown. A finding number belongs to one finding in all reports of the folder and is never given to another one.

Writes only into `<target>/.project/review/`, only where the ignore rule `/.project/review/` stands in `.gitignore`, and
checks the whole report before the first write. One file per report (`<UTC time>.json`), the one source of the facts; the
Markdown view is made on demand and never stored. Only the current format (schema_version 2) is read; a report of another
format is refused with its path and never read, migrated or overwritten.
Usage: python3 -B review_report.py save|show|set-status|refuted|carried|render --target <repository> ..."""
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the entry file locates its own scripts folder
import messages_base  # noqa: E402
from messages_base import Failure  # noqa: E402
from runtime_context import resolve  # noqa: E402

SCHEMA_VERSION = 2
MODES = ('full', 'delta')
HEX = re.compile(r'^[0-9a-f]{64}$')
FOLDER = '.project/review'
IGNORE_RULE = '/.project/review/'
STATUSES = ('open', 'confirmed', 'refuted', 'fixed', 'decided')
CLASSES = ('clear', 'open', 'test')
SIZES = ('S', 'M', 'L')
VERDICTS = ('confirmed', 'refuted', 'unclear')
# status -> the statuses a finding may move to; 'open' to 'open' is the verdict "unclear" and needs a reason.
TRANSITIONS = {'open': ('open', 'confirmed', 'refuted', 'decided'), 'confirmed': ('fixed', 'decided'),
               'refuted': (), 'fixed': (), 'decided': ()}
NEEDS_REASON = ('refuted', 'decided')
FINDING_ID = re.compile(r'^[1-9][0-9]*\.[1-9][0-9]*$')
GROUP_ID = re.compile(r'^G[1-9][0-9]*$')
NAME = re.compile(r'^[0-9]{8}T[0-9]{6}Z\.json$')
FINDING_TEXTS = ('title', 'expected', 'observed', 'proposal', 'test')


def now():
    return datetime.now(timezone.utc)


def stamp(moment):
    return moment.strftime('%Y%m%dT%H%M%SZ')


def iso(moment):
    return moment.strftime('%Y-%m-%dT%H:%M:%SZ')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def real_dir(root, relative):
    """The folder below root, with no link on the way; None when it does not exist."""
    current = Path(root)
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            raise Failure('review_link_in_path', path=current)
        if not current.exists():
            return None
        if not current.is_dir():
            raise Failure('review_not_a_folder', path=current)
    return current


def ignore_effective(root):
    path = Path(root) / '.gitignore'
    if path.is_symlink() or not path.is_file():
        return False
    try:
        lines = path.read_text(encoding='utf-8').split('\n')
    except (OSError, UnicodeDecodeError):
        return False
    return IGNORE_RULE in [line.rstrip('\r') for line in lines]


def read_evidence(root, path):
    """The bytes of a public file of the repository named by a relative path; a link, a path that leaves the repository
    and private places are refused."""
    parts = Path(path).parts
    if (not isinstance(path, str) or not path or Path(path).is_absolute() or '..' in parts or '.git' in parts
            or parts[0] == '.project'):
        raise Failure('review_evidence_invalid', path=path)
    current = Path(root)
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise Failure('review_evidence_invalid', path=path)
    if not current.is_file():
        raise Failure('review_evidence_missing', path=path)
    try:
        return current.read_bytes()
    except OSError as exc:
        raise Failure('review_evidence_missing', path=path) from exc


def check_text(value, finding):
    if not isinstance(value, str):
        raise Failure('review_finding_incomplete', finding=finding)


def same_title(first, second):
    """Two findings are the same finding when their titles agree apart from case and white space."""
    return ' '.join(first.casefold().split()) == ' '.join(second.casefold().split())


def history(root):
    """The newest state of every finding number over all stored reports: number -> (report name, finding)."""
    state = {}
    for name in reports(root):
        for finding in load(Path(root) / FOLDER / name)['findings']:
            state[finding['id']] = (name, finding)
    return state


def decide(root, prior, verdict, reason, moment):
    """Status, verdict, reason and time of a finding of the draft: from the verdict of the draft when it is new or judged
    again, from the stored finding when it is carried over without a verdict, and never changed by a verdict when it is
    decided or fixed, or confirmed or refuted with its cited files unchanged. An open one may be judged again."""
    fresh = ({'confirmed': 'confirmed', 'refuted': 'refuted'}.get(verdict, 'open'), verdict, reason, moment)
    if prior is None:
        return fresh
    kept = (prior['status'], prior['verdict'], prior['reason'], prior['updated_at'])
    if prior['status'] in ('decided', 'fixed') or (prior['status'] in ('confirmed', 'refuted') and not with_stale(root, prior)['stale']):
        return kept
    return kept if verdict is None else fresh


def text_list(value):
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


def check_mode(draft, commit):
    """The parts that say what a report covers: `mode`, `base`, `full_base`, `delta` and `escalation`. A full report has no
    base and no delta and is its own full base; a report of the changes names its base, the full report it continues, the
    files, requirements and texts of the changes with the hashes of the files, and has no reason for a full check."""
    mode = draft.get('mode')
    if mode not in MODES or not text_list(draft.get('escalation')):
        raise Failure('review_report_incomplete')
    if mode == 'full':
        if not {'base', 'delta'} <= set(draft) or draft['base'] is not None or draft['delta'] is not None or draft.get('full_base') != commit:
            raise Failure('review_report_incomplete')
        return mode
    delta = draft.get('delta')  # a missing key is judged below like a wrong value
    if (not all(isinstance(draft.get(key), str) and draft[key] for key in ('base', 'full_base')) or not isinstance(commit, str)
            or not commit or draft['escalation'] or not isinstance(delta, dict) or set(delta) != {'files', 'requirements', 'standards_only', 'hashes'}
            or not all(text_list(delta[key]) for key in ('files', 'requirements', 'standards_only'))
            or not isinstance(delta['hashes'], dict)
            or not all(isinstance(name, str) and isinstance(digest, str) and HEX.match(digest) for name, digest in delta['hashes'].items())):
        raise Failure('review_report_incomplete')
    return mode


def check_draft(draft, root):
    """The finished report from the draft a skill hands over: every part checked, the hashes of the cited files computed
    now and the numbers compared with all stored reports. Raises before anything is written."""
    known = history(root)
    if not isinstance(draft, dict) or not isinstance(draft.get('findings'), list):
        raise Failure('review_report_incomplete')
    groups = draft.get('groups')
    if not isinstance(groups, list) or not groups:
        raise Failure('review_report_incomplete')
    group_ids = []
    for group in groups:
        if not isinstance(group, dict) or not GROUP_ID.match(str(group.get('id'))) or not isinstance(group.get('title'), str):
            raise Failure('review_report_incomplete')
        group_ids.append(group['id'])
    if len(set(group_ids)) != len(group_ids):
        raise Failure('review_report_incomplete')
    done = draft.get('completeness')
    if (not isinstance(done, dict) or not all(isinstance(done.get(key), int) and not isinstance(done.get(key), bool) and done[key] >= 0
                                              for key in ('checked', 'total')) or done['checked'] > done['total']
            or not isinstance(done.get('unchecked'), list) or not all(isinstance(item, str) for item in done['unchecked'])):
        raise Failure('review_report_incomplete')
    not_read = draft.get('not_read', [])
    if not isinstance(not_read, list) or not all(isinstance(item, str) for item in not_read):
        raise Failure('review_report_incomplete')
    commit = draft.get('commit')
    if commit is not None and not isinstance(commit, str):
        raise Failure('review_report_incomplete')
    mode = check_mode(draft, commit)
    if len(done['unchecked']) != done['total'] - done['checked'] or (mode == 'delta' and done['total'] != len(draft['delta']['requirements'])):
        raise Failure('review_report_incomplete')  # R62: the unchecked ones are named; R66: the total counts the requirements of the changed set
    moment = iso(now())
    findings, seen = [], set()
    for item in draft['findings']:
        identity = item.get('id') if isinstance(item, dict) else None
        if not isinstance(identity, str) or not FINDING_ID.match(identity):
            raise Failure('review_report_incomplete')
        if identity in seen:
            raise Failure('review_finding_duplicate', finding=identity)
        seen.add(identity)
        for key in FINDING_TEXTS:
            check_text(item.get(key), identity)
        prior = known.get(identity)
        if prior is not None and not same_title(prior[1]['title'], item['title']):
            raise Failure('review_finding_number_taken', finding=identity, path=Path(root) / FOLDER / prior[0])
        prior = prior[1] if prior is not None else None
        requirements = item.get('requirements', [])
        if not isinstance(requirements, list) or not all(isinstance(entry, str) for entry in requirements):
            raise Failure('review_finding_incomplete', finding=identity)
        if (item.get('group') not in group_ids or item.get('size') not in SIZES or item.get('class') not in CLASSES
                or not isinstance(item.get('managed'), bool) or item.get('status', 'open') != 'open'
                or item.get('verdict') not in (None,) + VERDICTS):
            raise Failure('review_finding_value', finding=identity)
        verdict, reason = item.get('verdict'), item.get('reason', '')
        if not isinstance(reason, str) or (verdict is not None and not reason.strip()):
            raise Failure('review_reason_missing', finding=identity)
        evidence = item.get('evidence', [])
        if not isinstance(evidence, list):
            raise Failure('review_finding_incomplete', finding=identity)
        cited = []
        for place in evidence:
            if (not isinstance(place, dict) or not isinstance(place.get('path'), str) or not isinstance(place.get('line'), int)
                    or isinstance(place['line'], bool) or place['line'] < 1):
                raise Failure('review_finding_incomplete', finding=identity)
            cited.append({'path': place['path'], 'line': place['line'], 'sha256': sha256(read_evidence(root, place['path']))})
        if verdict is None and not prior:  # R63: every new finding is judged before it is stored
            raise Failure('review_verdict_missing', finding=identity)
        status, verdict, reason, updated = decide(root, prior, verdict, reason, moment)
        findings.append({'id': identity, 'group': item['group'], 'size': item['size'], 'requirements': requirements,
                         'title': item['title'], 'expected': item['expected'], 'observed': item['observed'], 'evidence': cited,
                         'proposal': item['proposal'], 'test': item['test'], 'class': item['class'], 'managed': item['managed'],
                         'status': status, 'verdict': verdict, 'reason': reason, 'updated_at': updated})
    return {'schema_version': SCHEMA_VERSION, 'created_at': moment, 'commit': commit, 'mode': draft['mode'], 'base': draft['base'],
            'full_base': draft['full_base'], 'delta': draft['delta'], 'escalation': draft['escalation'], 'completeness': done,
            'groups': groups, 'findings': findings, 'not_read': not_read}


def load(path):
    """A stored report in the current format; anything else is refused with its path."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise Failure('review_report_unsupported', path=path) from exc
    if (not isinstance(data, dict) or data.get('schema_version') != SCHEMA_VERSION or not isinstance(data.get('findings'), list)
            or not isinstance(data.get('groups'), list) or data.get('mode') not in MODES):
        raise Failure('review_report_unsupported', path=path)
    return data


def reports(root):
    """The names of the stored reports, oldest first. A file with another name in the folder is foreign and left alone."""
    folder = real_dir(root, FOLDER)
    return [] if folder is None else sorted(entry.name for entry in folder.iterdir() if NAME.match(entry.name) and entry.is_file())


def path_of(root, name):
    names = reports(root)
    if name is None:
        if not names:
            raise Failure('review_report_missing', path=Path(root) / FOLDER)
        name = names[-1]
    elif name not in names:
        raise Failure('review_report_missing', path=Path(root) / FOLDER / str(name))
    return Path(root) / FOLDER / name


def write(root, name, data):
    """Atomic write of one report into the review folder; a failed write leaves an existing report as it was."""
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / ('.' + name + '.tmp')
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.replace(temporary, folder / name)
    except OSError as exc:
        if temporary.exists():
            temporary.unlink()
        raise Failure('review_write_failed', path=folder / name) from exc


def with_stale(root, finding):
    """The finding with `stale`: true when a cited file differs from the file at the time of the report or is gone."""
    stale = False
    for place in finding['evidence']:
        try:
            stale = stale or sha256(read_evidence(root, place['path'])) != place['sha256']
        except Failure:
            stale = True
    return dict(finding, stale=stale)


def save(root, draft):
    if not ignore_effective(root):
        raise Failure('review_ignore_missing', path=Path(root) / '.gitignore')
    real_dir(root, FOLDER)  # a link or a file on the way is refused before the first write
    report = check_draft(draft, root)
    name = stamp(now()) + '.json'
    moment = now()
    while name in reports(root):  # two saves in one second never replace a report
        moment += timedelta(seconds=1)
        name = stamp(moment) + '.json'
    write(root, name, report)
    return {'report': name, 'path': str(Path(root) / FOLDER / name), 'findings': len(report['findings'])}


def show(root, name, status):
    path = path_of(root, name)
    data = load(path)
    findings = [with_stale(root, finding) for finding in data['findings'] if status is None or finding['status'] == status]
    return {'report': path.name, 'created_at': data['created_at'], 'commit': data.get('commit'), 'mode': data['mode'],
            'base': data.get('base'), 'full_base': data.get('full_base'), 'delta': data.get('delta'),
            'escalation': data.get('escalation', []), 'completeness': data['completeness'], 'groups': data['groups'],
            'findings': findings, 'not_read': data.get('not_read', [])}


def locate(root, name, identity):
    """The named report, else the newest one that holds the finding (the newest report when none does)."""
    if name is None:
        for candidate in reversed(reports(root)):
            if any(finding['id'] == identity for finding in load(Path(root) / FOLDER / candidate)['findings']):
                return Path(root) / FOLDER / candidate
    return path_of(root, name)


def set_status(root, name, identity, status, reason):
    path = locate(root, name, identity)
    data = load(path)
    for finding in data['findings']:
        if finding['id'] != identity:
            continue
        if status not in TRANSITIONS[finding['status']]:
            raise Failure('review_status_change', finding=identity)
        if (status in NEEDS_REASON or status == finding['status']) and not (reason or '').strip():
            raise Failure('review_reason_missing', finding=identity)
        finding['status'] = status
        finding['verdict'] = {'confirmed': 'confirmed', 'refuted': 'refuted', 'open': 'unclear'}.get(status, finding['verdict'])
        finding['reason'] = reason or finding['reason']
        finding['updated_at'] = iso(now())
        write(root, path.name, data)
        return {'report': path.name, 'finding': identity, 'status': status, 'verdict': finding['verdict']}
    raise Failure('review_finding_unknown', finding=identity)


def refuted(root):
    """Every finding whose newest state in any stored report is refuted, with its reason and whether a cited file changed
    since: a later review leaves out those that are not stale."""
    return {'refuted': [dict(with_stale(root, finding), report=name) for name, finding in history(root).values()
                        if finding['status'] == 'refuted']}


def carried(root):
    """The findings whose newest state in any stored report is open or confirmed, with `stale` and the report that holds
    that state: a new review lists those with `stale` false again and examines the others anew; fixed, decided and refuted
    findings are not carried. `used` names every number ever stored with title, status and `stale`, so that a new finding
    gets a free number and a decided, fixed or refuted one is not reported again as new."""
    names = reports(root)
    state = sorted(history(root).values(), key=lambda entry: [int(part) for part in entry[1]['id'].split('.')])
    checked = [(name, with_stale(root, finding)) for name, finding in state]
    return {'report': names[-1] if names else None,
            'carried': [dict(finding, report=name) for name, finding in checked if finding['status'] in ('open', 'confirmed')],
            'used': [{'id': finding['id'], 'title': finding['title'], 'status': finding['status'], 'stale': finding['stale'],
                      'report': name} for name, finding in checked]}


def render(root, name, texts, language):
    """The Markdown view of a report; its words come from the message files, the layout (marks) is format."""
    words = texts.section('review_report', language)
    data = show(root, name, None)
    done = data['completeness']
    counts = dict(checked=done['checked'], total=done['total'], unchecked=', '.join(done['unchecked']) or words['none'])
    if data['mode'] == 'delta':
        depth = words['depth_delta'].format(base=data['base'], full_base=data['full_base'], **counts)
    else:
        depth = words['depth'].format(**counts)
        if data['escalation']:
            depth += ' ' + words['escalated'].format(reasons=', '.join(words['reasons'].get(code, code) for code in data['escalation']))
    shown = [f for f in data['findings'] if f['status'] != 'refuted']
    lines = ['# ' + words['title'].format(report=data['report'], created=data['created_at']), '', depth,
             words['refuted_hidden'].format(count=len(data['findings']) - len(shown)), '']
    for group in data['groups']:
        lines += ['## ' + group['id'] + ' ' + group['title'], '']
        for finding in (f for f in shown if f['group'] == group['id']):
            places = ', '.join('`%s:%d`' % (place['path'], place['line']) for place in finding['evidence']) or words['none']
            lines += ['### %s %s' % (finding['id'], finding['title']),
                      '- ' + ' | '.join([words['status'][finding['status']], words['class'][finding['class']], finding['size'],
                                         ', '.join(finding['requirements']) or words['none']]
                                        + ([words['managed']] if finding['managed'] else [])
                                        + ([words['stale']] if finding['stale'] else [])),
                      '- %s: %s' % (words['expected'], finding['expected']), '- %s: %s' % (words['observed'], finding['observed']),
                      '- %s: %s' % (words['evidence'], places), '- %s: %s' % (words['proposal'], finding['proposal']),
                      '- %s: %s' % (words['test'], finding['test'])]
            if finding['reason']:
                lines.append('- %s: %s' % (words['reason'], finding['reason']))
            lines.append('')
    if data['not_read']:
        lines += ['## ' + words['not_read'], ''] + ['- ' + item for item in data['not_read']] + ['']
    return '\n'.join(lines)


def add_arguments(parser):
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('save', 'show', 'set-status', 'refuted', 'carried', 'render'):
        sub = commands.add_parser(name)
        sub.add_argument('--target', type=Path, required=True, help='The reviewed repository')
        if name not in ('save', 'refuted', 'carried'):
            sub.add_argument('--report', help='Name of a stored report; the newest when omitted')
        if name == 'save':
            sub.add_argument('--input', type=Path, required=True, help='The draft of the report, a JSON file outside the repository')
        if name == 'show':
            sub.add_argument('--status', choices=STATUSES)
        if name == 'set-status':
            sub.add_argument('--finding', required=True)
            sub.add_argument('--status', choices=STATUSES, required=True)
            sub.add_argument('--reason', default='')


def operate(args, language, out, *, ctx):
    root = args.target
    if args.command not in ('save', 'set-status'):
        args.changed = 'none'  # these commands only read
    if args.command == 'save':
        try:
            draft = json.loads(args.input.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise Failure('review_report_incomplete') from exc
        result = save(root, draft)
    elif args.command == 'show':
        result = show(root, args.report, args.status)
    elif args.command == 'set-status':
        result = set_status(root, args.report, args.finding, args.status, args.reason)
    elif args.command == 'refuted':
        result = refuted(root)
    elif args.command == 'carried':
        result = carried(root)
    else:
        out.write(render(root, args.report, ctx.texts, language) + '\n')
        return False
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return False


def main(argv, ctx):
    return messages_base.run('review', argv, ctx.plugin, sys.stdout, sys.stderr, add_arguments,
                             lambda args, language, out: operate(args, language, out, ctx=ctx), ctx.texts,
                             saved_language=lambda args: messages_base.saved_language_in(args.target))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], resolve(__file__)))

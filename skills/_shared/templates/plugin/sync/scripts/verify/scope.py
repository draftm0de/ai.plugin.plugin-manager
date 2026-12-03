#!/usr/bin/env python3
"""Scope review (REVIEW=1): collects the evidence SCOPE.md names; never claims that a requirement is met. Read-only.
Usage: python3 -B scripts/verify/scope.py --source <repository>. Managed by the plugin manager: do not edit."""
import json
from pathlib import Path
import re
import subprocess
import sys
from common import failure, run_command, safe, skeleton_marker

TEXT_SUFFIXES = ('.md',)
CODE_SUFFIXES = ('.py', '.sh', '.js', '.ts')
EXCLUDED_PARTS = ('fixtures', 'candidate', 'jobs', 'runs', 'node_modules', '__pycache__')
EXCLUDED_NAMES = ('state.md', 'profile.md')
PUBLIC_DOT_ROOTS = ('.github', '.gitignore', '.gitattributes')  # the only root entries with a leading dot that belong to the inventory


def inventory(root):
    """The public skill texts, documentation pages, sources and tests of the repository and, as `other`, every further public
    file (message texts, templates, manifests, root configuration) except SCOPE.md, so that a review is not limited
    to the pointers of SCOPE.md. Git decides what is ignored; without a Git answer there is no inventory (None)."""
    try:
        listed = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(root), 'ls-files', '-z', '--cached',
                                 '--others', '--exclude-standard'], capture_output=True, check=True, timeout=30).stdout
        names = sorted(set(filter(None, listed.decode('utf-8').split('\0'))))
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    found = {'texts': [], 'documentation': [], 'sources': [], 'tests': [], 'other': []}
    for name in names:
        parts = Path(name).parts
        suffix = Path(name).suffix
        below = parts[1:] if parts[0] in PUBLIC_DOT_ROOTS else parts  # every other part with a leading dot (.git, .project, .idea, .claude) stays out
        if (any(p.startswith('.') or p in EXCLUDED_PARTS for p in below) or parts[-1] in EXCLUDED_NAMES):
            continue
        try:
            if not safe(root, name).is_file():
                continue
        except (OSError, ValueError):
            continue
        top = parts[0] if len(parts) > 1 else ''
        if top in ('skills', 'commands') and suffix in TEXT_SUFFIXES:
            found['texts'].append(name)
        elif (top == 'docs' or not top and parts[0].startswith('README')) and suffix in TEXT_SUFFIXES:
            found['documentation'].append(name)
        elif top in ('skills', 'scripts') and suffix in CODE_SUFFIXES:
            found['sources'].append(name)
        elif top == 'tests' and suffix in CODE_SUFFIXES + TEXT_SUFFIXES:
            found['tests'].append(name)
        elif name != 'SCOPE.md':
            found['other'].append(name)
    return found


def scope_review(root):
    """Collect bounded, explicit evidence. Never claim semantic compliance or run code."""
    import hashlib
    root = Path(root).expanduser().resolve()
    findings = []
    requirements = []
    evidence = []

    def finding(code, file, line, observed, reason, recommendation, requirement=None):
        findings.append(dict(code=code, requirement=requirement, file=file, line=line,
                             observed=observed, reason=reason, recommendation=recommendation))

    def read_text(relative):
        path = safe(root, relative)
        if path.stat().st_size > 512_000:
            raise failure('REVIEW_FILE_TOO_LARGE', path=str(path))
        content = path.read_bytes()
        text = content.decode('utf-8')
        evidence.append({'file': relative, 'sha256': hashlib.sha256(content).hexdigest()})
        return text

    def pointer(relative, field):
        parts = Path(relative).parts
        allowed = ('skills', 'scripts', 'tests') if field == 'Source' else ('tests',)
        name = Path(relative).name
        suffix = Path(relative).suffix
        # Published templates, hash files and message texts of a skill are source too, with their own file types.
        delivered = field == 'Source' and len(parts) > 3 and parts[0] == 'skills' and parts[2] in ('templates', 'manifests', 'messages')
        readable = suffix in ('.py', '.md', '.sh', '.js', '.ts') or delivered and (
            suffix in ('.json', '.yml') or name in ('Makefile', 'pre-commit'))
        hidden = [p for p in parts if p.startswith('.') and not (delivered and p == '.github' and suffix == '.yml')]
        if (not parts or parts[0] not in allowed or hidden or any(p in
                ('fixtures', 'candidate', 'jobs', 'runs', 'node_modules', '__pycache__') for p in parts)
                or not readable or name in ('state.md', 'profile.md')):
            raise failure('REVIEW_PATH_NOT_ALLOWED', path=str(relative))
        return read_text(relative)

    try:
        scope_text = read_text('SCOPE.md')
    except (OSError, ValueError, UnicodeError) as exc:
        finding('scope_unavailable', 'SCOPE.md', 1, str(exc), 'No readable agreed target is available.',
                'Provide SCOPE.md with confirmed requirements; do not infer requirements from code.')
        scope_text = ''
    headings = list(re.finditer(r'^## (R[1-9][0-9]*):[ \t]*(.+)$', scope_text, re.M))
    seen = set()
    if headings:
        preamble = scope_text[:headings[0].start()]
        if re.findall(r'^Status:[ \t]*(\S[^\n]*)$', preamble, re.M) != ['confirmed']:
            finding('scope_unconfirmed', 'SCOPE.md', 1, 'Scope status is not uniquely confirmed.',
                    'The overall target still requires agreement.', 'Confirm the scope with the user; never promote it automatically.')
    for match in headings:
        next_heading = re.search(r'^## ', scope_text[match.end():], re.M)
        end = match.end() + next_heading.start() if next_heading else len(scope_text)
        body = scope_text[match.end():end]
        identifier, title = match.groups()
        line = scope_text[:match.start()].count('\n') + 1
        item = dict(id=identifier, title=title.strip(), line=line, semantic_status='unverified',
                    test_execution='not_run', sources=[], tests=[])
        requirements.append(item)
        def fields(name):
            return re.findall(r'^' + name + r':[ \t]*(\S[^\n]*)$', body, re.M)
        if identifier in seen:
            finding('duplicate_requirement', 'SCOPE.md', line, identifier, 'Requirement IDs must be unique.',
                    'Resolve the duplicate without discarding agreed requirements.', identifier)
        seen.add(identifier)
        statuses = fields('Status')
        if statuses != ['confirmed']:
            finding('requirement_unconfirmed', 'SCOPE.md', line, 'Status is not uniquely confirmed.',
                    'Draft requirements cannot establish compliance.', 'Ask the user to confirm or clarify this requirement.', identifier)
        acceptance = fields('Acceptance')
        if len(acceptance) != 1:
            finding('acceptance_missing', 'SCOPE.md', line, 'One acceptance criterion is required.',
                    'A title alone is not a testable target.', 'Record a confirmed observable acceptance criterion.', identifier)
        item['acceptance'] = acceptance[0] if len(acceptance) == 1 else None
        for field, key in (('Source', 'sources'), ('Test', 'tests')):
            refs = fields(field)
            if not refs:
                finding('missing_' + key, 'SCOPE.md', line, 'No ' + field + ' evidence pointer.',
                        'No evidence has been supplied; this does not prove the feature is absent.',
                        'Locate relevant public ' + field.lower() + ' files or report the gap.', identifier)
            for ref in refs:
                try:
                    content = pointer(ref, field)
                    item[key].append(ref)
                    if field == 'Source' and ref.startswith('skills/') and ref.endswith('.py'):
                        import ast
                        try:
                            tree = ast.parse(content)
                            imports = [(n.module, n.lineno) for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.level == 0]
                            imports += [(a.name, n.lineno) for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
                            for module, import_line in imports:
                                if module.startswith('scripts.'):
                                    development_file = module.replace('.', '/') + '.py'
                                    if safe(root, development_file).is_file():
                                        finding('runtime_imports_development_tool', ref, import_line, 'Import ' + module + ' resolves to root development tooling.',
                                                'Root scripts are not bundled plugin runtime.', 'Move the required runtime module into the distributed skill and update imports/tests.', identifier)
                        except SyntaxError as exc:
                            finding('source_syntax_error', ref, exc.lineno or 1, 'Python syntax cannot be parsed.',
                                    'The supplied source is not syntactically valid Python.', 'Correct the syntax and rerun the review.', identifier)
                    marker = skeleton_marker(content, python=ref.endswith('.py'))
                    if field == 'Source' and marker is not None and 'templates' not in Path(ref).parts:  # a template's marker is the text of the repositories generated from it
                        finding('skeleton_unimplemented', ref, marker, 'Explicit unimplemented skeleton marker.',
                                'This source disclaims functional behavior.', 'Implement the confirmed requirement and add acceptance tests before removing the marker.', identifier)
                except (OSError, ValueError, UnicodeError) as exc:
                    finding('evidence_unavailable', 'SCOPE.md', line, field + ': ' + ref + ': ' + str(exc),
                            'The evidence cannot safely be inspected.', 'Use an existing public repository-relative source/test file; never follow private paths or symlinks.', identifier)
    if not headings:
        finding('requirements_missing', 'SCOPE.md', 1, 'No R-numbered requirements.',
                'There is no explicit target for a source comparison.', 'Confirm requirements and acceptance criteria before implementing domain behavior.')
    try:
        legacy_tests = safe(root, 'tests/regression').exists()
    except ValueError:
        legacy_tests = False
        finding('unsafe_test_layout', 'tests/regression', 1, 'Symlink test directory was not followed.',
                'Review must stay inside public repository files.', 'Review and resolve the symlink explicitly.')
    if legacy_tests:
        finding('legacy_test_layout', 'tests/regression', 1, 'Separate regression directory.',
                'Regressions belong to their test type.', 'Classify these tests under unit, integration, contracts, behavior or native; preserve every test.')
    for relative in ('AGENTS.md', 'docs/architecture.md'):
        try:
            read_text(relative)
        except (OSError, ValueError, UnicodeError) as exc:
            finding('development_rules_unavailable', relative, 1, str(exc), 'Development rules are not available.',
                    'Add reviewed repository development rules; preserve existing instructions.')
    return {'status': 'needs_attention' if findings else 'ready_for_source_review',
            'semantic_status': 'unverified', 'target_code_executed': False, 'test_execution': 'not_run',
            'requirements': requirements, 'findings': findings, 'evidence': evidence, 'inventory': inventory(root),
            'limitations': ['Evidence pointers and hashes do not prove requirement fulfillment or passing tests.',
                           'The review skill must separately compare confirmed criteria with source and test logic and cite actual lines.',
                           'Only explicit public evidence files are inspected and hashed; the inventory only names further public files; private data, host acceptance and remote contents are excluded.']}


def add_arguments(parser):
    parser.add_argument('--source', type=Path, default=Path.cwd(), help='Project repository root')


def operate(args, language, out):
    result = scope_review(args.source)
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result['status'] != 'ready_for_source_review'


def main(argv=None):
    return run_command(__file__, argv, add_arguments, operate)


if __name__ == '__main__':
    sys.exit(main())

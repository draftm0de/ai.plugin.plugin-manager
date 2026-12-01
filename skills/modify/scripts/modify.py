#!/usr/bin/env python3
"""Change what a plugin or marketplace repository states about itself (R24): name, display name, description.

The kind comes from the configuration evidence of the workpackage, never from the call. All files of one change are
written in one rollback-capable transaction. Nothing is committed, pushed, installed or published, and no
documentation or tests are rewritten. The shared generator library is imported from skills/_shared/scripts."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '_shared/scripts'))
import workflows as flow  # noqa: E402

NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
PUBLISH_NOTE = ('The changed files are committed files left unversioned; commit and push them yourself '
                '(plugin and marketplace repositories separately). Nothing was committed, pushed, installed or published.')
DOCS_NOTE = ('Call forms (/<name>:<skill> or $<name>:<skill>, <name>@<marketplace>), documentation and tests that name the old values are not '
             'rewritten here; refresh the documentation with /plugin-manager:docs (in Codex: $plugin-manager:docs).')


def check_values(name, display_name, description):
    if name is not None and not NAME.fullmatch(name):
        raise flow.failure('invalid_name')
    if display_name is not None and not display_name.strip():
        raise flow.failure('empty_display_name')
    if description is not None and not description.strip():
        raise flow.failure('empty_description')


def modify(root, *, name=None, display_name=None, description=None, plugin=flow.OWNER, dry_run=False, message_language=None, locations=None):
    """Change name, display name and/or description. A dry run answers with the question that names every file
    (write_request, as the generators do); the writing run lists what it wrote (result_message)."""
    values = dict(name=name, display_name=display_name, description=description, plugin=plugin, locations=locations)
    planned = change(root, dry_run=True, **values)
    messages = flow.state_helper().messages
    language = messages.language_for(root, message_language)
    paths = planned['would_change']
    if dry_run:
        entries = [(os.path.relpath(path, flow.safe_path(root)), 'change' if Path(path).exists() else 'create') for path in paths]
        return dict(planned, write_request=messages.write_request(entries, language), write_declined=messages.write_declined(language))
    existing = {path for path in paths if Path(path).exists()}
    done = change(root, dry_run=False, **values)
    return dict(done, result_message=flow.written(flow.safe_path(root), done['changed'], existing, language))


def change(root, *, name=None, display_name=None, description=None, plugin=flow.OWNER, dry_run=False, locations=None):
    """Change name, display name and/or description of the plugin or marketplace at `root`.
    dry_run writes nothing and lists the files that would change (`would_change`), to show the consequences first."""
    check_values(name, display_name, description)
    if name is None and display_name is None and description is None:
        raise flow.failure('nothing_to_change')
    root = flow.safe_path(root)
    evidence, _ = flow.load_evidence(root, plugin, locations)
    if evidence is None:
        raise flow.failure('not_configured')
    if evidence['kind'] == 'plugin':
        return modify_plugin(root, evidence, name, display_name, description, plugin, dry_run, locations)
    if evidence['kind'] == 'marketplace':
        return modify_marketplace(root, evidence, name, display_name, description, plugin, dry_run, locations)
    raise flow.failure('unsupported_format', detail='Unsupported kind in the configuration evidence: ' + str(evidence['kind']), path=root / '.project/plugins' / plugin / 'config.json')


def write(files, dry_run):
    """(changed, pending): the files written now and the files whose bytes differ. A dry run writes nothing."""
    pending = [str(path) for path, content in files.items() if not path.exists() or path.read_bytes() != content]
    return ([], pending) if dry_run else (flow.apply(files, list(files)), pending)


def display_name_of(manifest):
    return manifest.get('extensions', {}).get('com.openai', {}).get('interface', {}).get('displayName', manifest['name'])


def available_marketplace(root, evidence):
    """The marketplace checkout named by the ignored local.json when it is present and carries the configured identity."""
    previous = flow.plugin_local_association(root)
    if not previous:
        return None
    candidate = flow.checkout_path(root, previous)
    if not (candidate / 'marketplace.json').is_file():
        return None
    return candidate if flow.market_identity(candidate)['name'] == evidence['marketplace']['name'] else None


def modify_plugin(root, evidence, name, display_name, description, plugin, dry_run=False, locations=None):
    verifier = flow.module(flow.given(locations).scripts / 'verify/__init__.py', 'trusted_verify')
    flow.check_distribution(root)
    verifier.plugin(root, locations)
    manifest = flow.read(root / 'plugin.json')
    if manifest['name'] != evidence['artifact']:
        raise flow.failure('identity_differs', detail='plugin.json carries another name than the configuration evidence (' + evidence['artifact'] + ')', path=root / 'plugin.json')
    new = json.loads(json.dumps(manifest))
    if name is not None:
        new['name'] = name
    if display_name is not None:
        new.setdefault('extensions', {}).setdefault('com.openai', {}).setdefault('interface', {})['displayName'] = display_name
    if description is not None:
        new['description'] = description
    values_changed = new != manifest
    engine = flow.module(flow.given(locations).templates / 'plugin/sync/scripts/plugin.py', 'trusted_payload')
    files = {root / 'plugin.json': flow.encode(new)}
    for path, data in engine.repository_files(new).items():
        files[root / path] = flow.encode(data)
    if new['name'] != manifest['name']:
        updated = dict(evidence)
        updated['artifact'] = new['name']
        files[root / flow.EVIDENCE_FILE.format(plugin=plugin)] = flow.encode(updated)
    market = available_marketplace(root, evidence)
    if market is not None:
        files.update(catalog_update(root, market, manifest, new, locations))
    changed, pending = write(files, dry_run)
    notes = [DOCS_NOTE, PUBLISH_NOTE] if pending else []
    remains = market is None and values_changed
    if remains:
        notes.insert(0, 'The marketplace checkout is not available: change the catalog entry of the plugin there (name, displayName, '
                        'description), then regenerate its catalogs.')
    return {'action': 'modify', 'kind': 'plugin', 'dry_run': dry_run, 'changed': changed, 'would_change': pending, 'published': False,
            'from': {'name': manifest['name'], 'displayName': display_name_of(manifest), 'description': manifest['description']},
            'to': {'name': new['name'], 'displayName': display_name_of(new), 'description': new['description']},
            'catalog_entry_remains': remains, 'affected_plugins': [], 'follow_up': notes}


def catalog_update(root, market, old, new, locations=None):
    """Files that carry the changed identity into the catalog entry of the plugin and the local checkout mapping."""
    verifier = flow.module(flow.given(locations).scripts / 'verify/__init__.py', 'trusted_verify')
    verifier.marketplace(market)
    if flow.git_tracked(market, '.local'):
        raise flow.failure('private_file_tracked', detail='Local configuration is tracked; review before writing private checkout mappings', path=market / '.local')
    url = flow.repository_url(new['repository'])
    config = flow.read(market / 'marketplace.json')
    entries, found = [], False
    for entry in config['plugins']:
        if entry.get('name') == old['name'] and entry.get('repository') and flow.repository_url(entry['repository']) == url:
            entries.append(flow.plugin_entry(new, url))
            found = True
            continue
        if new['name'] != old['name'] and entry.get('name') == new['name']:
            raise flow.failure('name_taken', detail='The name ' + new['name'] + ' is already registered in the marketplace for another plugin', name=new['name'])
        entries.append(entry)
    if not found:
        raise flow.failure('not_listed', detail='The marketplace does not list this plugin (name and repository); associate it first (/plugin-manager:setup, in Codex: $plugin-manager:setup)', path=market)
    config['plugins'] = entries
    local = flow.read(market / '.local/marketplace.json', {})
    sources = local.get('sources', {})
    if old['name'] in sources and flow.checkout_path(market, sources[old['name']]).resolve() != root.resolve():
        raise flow.failure('checkout_differs', detail='Existing local checkout differs; review this mapping before replacement', path=market / '.local/marketplace.json')
    if new['name'] != old['name']:
        sources.pop(old['name'], None)
        sources[new['name']] = os.path.relpath(root, market)
        local['sources'] = sources
    files = {market / 'marketplace.json': flow.encode(config)}
    files.update(flow.catalog_files(market, config, locations))
    if new['name'] != old['name']:
        files[market / '.local/marketplace.json'] = flow.encode(local)
    return files


def modify_marketplace(root, evidence, name, display_name, description, plugin, dry_run=False, locations=None):
    if description is not None:
        raise flow.failure('description_marketplace', detail='A marketplace has no description; change its name or display name')
    verifier = flow.module(flow.given(locations).scripts / 'verify/__init__.py', 'trusted_verify')
    verifier.marketplace(root)
    config = flow.read(root / 'marketplace.json')
    if config['name'] != evidence['artifact']:
        raise flow.failure('identity_differs', detail='marketplace.json carries another name than the configuration evidence (' + evidence['artifact'] + ')', path=root / 'marketplace.json')
    new = dict(config)
    if name is not None:
        new['name'] = name
    if display_name is not None:
        new['displayName'] = display_name
    files = {root / 'marketplace.json': flow.encode(new)}
    files.update(flow.catalog_files(root, new, locations))
    if new['name'] != config['name']:
        updated = dict(evidence)
        updated['artifact'] = new['name']
        files[root / flow.EVIDENCE_FILE.format(plugin=plugin)] = flow.encode(updated)
    sources = flow.read(root / '.local/marketplace.json', {}).get('sources', {})
    affected = [{'name': key, 'path': value} for key, value in sorted(sources.items())] if new['name'] != config['name'] else []
    changed, pending = write(files, dry_run)
    notes = []
    if affected:
        notes.append('Plugin repositories keep the old marketplace name in their configuration; in each, run /plugin-manager:setup (in Codex: $plugin-manager:setup) '
                     '(association) so associate takes the new name. They were not changed.')
    if pending:
        notes += [DOCS_NOTE, PUBLISH_NOTE]
    return {'action': 'modify', 'kind': 'marketplace', 'dry_run': dry_run, 'changed': changed, 'would_change': pending, 'published': False,
            'from': {'name': config['name'], 'displayName': config.get('displayName', config['name'])},
            'to': {'name': new['name'], 'displayName': new.get('displayName', new['name'])},
            'catalog_entry_remains': False, 'affected_plugins': affected, 'follow_up': notes}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='The plugin or marketplace repository, never the Manager installation')
    parser.add_argument('--name', help='New technical name (lowercase kebab-case)')
    parser.add_argument('--display-name', help='New display name')
    parser.add_argument('--description', help='New description (plugin only)')
    parser.add_argument('--plugin', default=flow.OWNER, help='Running plugin that owns the workpackage evidence')
    parser.add_argument('--dry-run', action='store_true', help='Write nothing; list the files that would change')
    parser.add_argument('--message-language', choices=('de', 'en'), help='Language of an error message: the language of the person\'s text; default the saved operator language, else English')
    args = parser.parse_args(argv)
    if args.name is None and args.display_name is None and args.description is None:
        parser.error('give at least one of --name, --display-name, --description')
    try:
        print(json.dumps(modify(args.root, name=args.name, display_name=args.display_name, description=args.description,
                                plugin=args.plugin, dry_run=args.dry_run, message_language=args.message_language), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        return flow.report_failure(exc, 'modify', args.root, args.message_language, None)


if __name__ == '__main__':
    sys.exit(main())

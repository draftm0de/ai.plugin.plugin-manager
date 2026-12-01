#!/usr/bin/env python3
"""Create separate repositories and associate plugins with their one marketplace. Never commit or publish."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the entry file locates its own scripts folder
from locations import Locations, given  # noqa: E402
from messages_base import Texts  # noqa: E402


def failure(code, **facts):
    """A failure with a catalogue code (setup/scripts/state/messages.py); still a ValueError."""
    return state_helper().messages.Failure(code, **facts)


def strict_json(text):
    """Reject ambiguous or non-round-trippable JSON before planning writes."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON field: ' + key)  # caught here
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError('Invalid JSON numeric constant: ' + value)  # caught here
    def finite_number(value):
        import math
        from decimal import Decimal
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('Invalid JSON numeric constant: ' + value)  # caught here
        if Decimal(value) != Decimal(str(number)):
            raise ValueError('Unsupported JSON numeric precision: ' + value)  # caught here
        return number
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_constant, parse_float=finite_number)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()


def safe_path(path):
    path = Path(os.path.abspath(Path(path).expanduser()))
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise failure('link_in_path', detail='Symlink target requires explicit review: ' + str(path), path=path)
    return path


def read(path, default=None):
    path = safe_path(path)
    if not path.exists() and default is not None:
        return default
    try:
        value = strict_json(path.read_text())
    except ValueError as exc:
        raise failure('unsupported_format', path=path, detail=str(exc)) from exc
    if not isinstance(value, dict):
        raise failure('unsupported_format', path=path, detail='Expected JSON object: ' + str(path))
    return value


def repository_url(value):
    if not isinstance(value, str) or not value.strip():
        raise failure('address_not_plain', detail='A GitHub address is needed, for example https://github.com/<owner>/<name>.git', address=value)
    value = value.strip().removesuffix('.git')
    match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)', value)
    if not match:
        raise failure('address_not_plain', address=value)
    return 'https://github.com/' + match[1]


def git(root, *args):
    """Run Git in `root`; returns its output, or None when Git exits with an error. A missing Git is a plain message."""
    try:
        return subprocess.check_output(['git', '-C', str(root), *args], text=True, stderr=subprocess.DEVNULL).strip()
    except FileNotFoundError:
        raise failure('git_missing') from None
    except subprocess.CalledProcessError:
        return None


def git_root(root):
    """The folder must itself be the root of a Git repository (a marketplace needs no origin)."""
    actual = git(root, 'rev-parse', '--show-toplevel')
    if actual is None:
        raise failure('not_a_repository', path=root)
    if Path(actual).resolve() != root.resolve():
        raise failure('inside_repository', path=root, root=actual)


def git_tracked(root, path):
    """Whether Git tracks anything at `path` in the repository at `root`."""
    listing = git(root, 'ls-files', '--', path)
    if listing is None:
        raise failure('not_a_repository', path=root)
    return bool(listing)


def suggested_repository(root):
    """The folder name as the suggested repository name in a command, or a placeholder when GitHub would not take it."""
    name = Path(root).resolve().name
    return name if re.fullmatch(r'[A-Za-z0-9_.-]+', name) else '<name>'


def git_repository(root, supplied=None):
    git_root(root)
    configured = git(root, 'config', '--get', 'remote.origin.url')
    if not configured:
        raise failure('no_origin', path=root, repo=suggested_repository(root))
    origin = repository_url(configured)
    if supplied and repository_url(supplied) != origin:
        raise failure('address_differs', address=supplied, origin=origin)
    return origin


def identity(name, display):
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name):
        raise failure('invalid_name', detail='Technical name is required in lowercase kebab-case')
    if not isinstance(display, str) or not display.strip():
        raise failure('empty_display_name', detail='Display name is required separately from technical name')


def file_mode(path, existed):
    """The mode a written file gets: an existing file keeps its own, a new one the usual mode of this machine."""
    if existed:
        return path.stat().st_mode & 0o777
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def written(root, changed, previous, message_language):
    """The finished list of what was written, with paths relative to the folder of the call (R50)."""
    relative = {path: os.path.relpath(path, root) for path in changed}
    return state_helper().messages.write_result(updated=[relative[p] for p in changed if p in previous],
                                                created=[relative[p] for p in changed if p not in previous], language=message_language)


def requested(action, root, files, replace, message_language):
    """The write-free answer of a --plan call: the question that names every file about to be written (R50)."""
    messages = state_helper().messages
    entries = [(os.path.relpath(path, root), 'change' if Path(path).exists() else 'create') for path in apply(files, replace, plan=True)]
    return {'action': action, 'changed': [], 'published': False,
            'write_request': messages.write_request(entries, message_language), 'write_declined': messages.write_declined(message_language)}


def apply(files, replace=(), plan=False):
    """Preflight the whole change, preserve foreign files, roll back on write failure. With plan nothing is written."""
    previous = {}
    changes = {}
    for path, content in files.items():
        path = safe_path(path)
        if path.exists() and not path.is_file():
            raise failure('wrong_type', detail='Not a regular file: ' + str(path), path=path)
        before = path.read_bytes() if path.exists() else None
        if before == content:
            continue
        if before is not None and path not in replace:
            raise failure('existing_differs', path=path)
        previous[path] = before
        changes[path] = content
    if plan:
        return [str(p) for p in changes]
    written = []
    try:
        for path, content in changes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                temp = Path(handle.name)
                handle.write(content)
            try:
                os.chmod(temp, file_mode(path, previous[path] is not None))  # a temporary file is private; the result is not
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
            written.append(path)
    except OSError:
        for path in reversed(written):
            if previous[path] is None:
                path.unlink()
            else:
                path.write_bytes(previous[path])
        raise
    return [str(p) for p in changes]


# Rules of the plugin template that only newly generated plugin repositories receive.
PLUGIN_ONLY_IGNORES = frozenset({'/.project/operator.json'})
# Rules every plugin repository needs where the machine-specific marketplace path is stored (never committed).
PLUGIN_REPO_IGNORES = frozenset({'/.project/plugins/*/local.json'})
OWNER = 'plugin-manager'  # the running plugin that owns the workpackage evidence of the plugin repositories
EVIDENCE_FILE = '.project/plugins/{plugin}/config.json'
LOCAL_FILE = '.project/plugins/' + OWNER + '/local.json'


def ignore_file(root, new_plugin=False, plugin_repo=False, locations=None):
    path = safe_path(root/'.gitignore')
    text = path.read_text() if path.exists() else ''
    for pattern in (given(locations).templates/'plugin/seed/gitignore.txt').read_text().splitlines():
        if not pattern or pattern.startswith('#'):
            continue
        if pattern in PLUGIN_ONLY_IGNORES and not new_plugin:
            continue
        if pattern in PLUGIN_REPO_IGNORES and not plugin_repo:
            continue
        if pattern not in text.splitlines():
            text = text.rstrip() + '\n' + pattern + '\n'
    # Evaluate the proposed repository rules with Git before writing either repo.
    # Global excludes must not mask unsafe committed rules on another machine.
    from repository_policy import git as isolated_git
    with tempfile.TemporaryDirectory(prefix='plugin-ignore-') as directory:
        shadow = Path(directory)
        if isolated_git(shadow, 'init', '--quiet', '--template=').returncode:
            raise failure('git_check_failed', detail='Cannot evaluate proposed Git ignore rules', path=root)
        (shadow/'.gitignore').write_text(text)
        nested = safe_path(root/'.local/.gitignore')
        if nested.exists():
            (shadow/'.local').mkdir()
            (shadow/'.local/.gitignore').write_bytes(nested.read_bytes())
        probe = LOCAL_FILE if plugin_repo else '.local/marketplace.json'
        result = isolated_git(shadow, 'check-ignore', '--no-index', '--', probe)
        if result.returncode not in (0, 1):
            raise failure('git_check_failed', detail='Cannot evaluate proposed Git ignore rules', path=root)
        if probe not in result.stdout.splitlines():
            raise failure('ignore_ineffective', detail='Ineffective Git ignore rules for ' + probe + ' in ' + str(root) +
                             '; review .gitignore and .local/.gitignore before writing associations', path=root)
    return path, text.encode()


def catalog_files(root, config, locations=None):
    engine = module(given(locations).templates/'marketplace/sync/scripts/marketplace.py', 'catalog_template')
    return {root/path: encode(data) for path, data in engine.expected(root, config).items()}


def template_source(kind, relative, locations=None):
    """Template file of a kind: synced files live in sync/, files created once in seed/."""
    for part in ('sync', 'seed'):
        path = given(locations).templates/kind/part/relative
        if path.is_file():
            return path
    raise failure('template_base', detail=f'No template {relative} for kind {kind}')


def template_files(kind, root, locations=None):
    files = {}
    for part in ('sync', 'seed'):
        folder = given(locations).templates/kind/part
        files.update({root/p.relative_to(folder): p.read_bytes() for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts})
    return files


def marketplace_start_page(language, filename, title, plugins, texts=None, locations=None):
    """The start page a new marketplace receives, in the expected structure; its texts then belong to the person."""
    from documentation import fill_listings
    text = (given(locations).templates/'documentation/marketplace'/filename).read_text(encoding='utf-8')
    texts = texts or Texts()
    summary = texts.section('files', language)['marketplace_summary']
    listed = [(entry.get('displayName') or entry['name'], entry.get('description', ''), entry.get('repository', '')) for entry in plugins]
    text = text.replace('{{TITLE}}', title).replace('{{SUMMARY}}', summary)
    return fill_listings(text, language, plugins=listed, texts=texts).rstrip('\n') + '\n'


def marketplace_pages(root, config, url, locations=None):
    """The documentation settings and generated pages a new marketplace lacks, so its start page has no dead links
    (R54). German and English, like the start pages; existing settings and pages are kept."""
    from documentation import installation_facts, language_policy, write_generated_pages
    settings = root/'docs/documentation.json'
    files = {}
    if settings.exists():
        policy = language_policy(root)
    else:
        policy = {'languages': ['de', 'en'], 'default_language': 'de'}
        files[settings] = encode({'schema_version': 1, 'extra_sources': [], 'open_questions': [], 'documentation': policy})
    with tempfile.TemporaryDirectory() as directory:  # built aside: nothing is written before the whole change is known
        stage = Path(directory).resolve()
        (stage/'marketplace.json').write_bytes(encode(config))
        for page in write_generated_pages(stage, policy, installation_facts(stage, recorded=url), unknown=True, locations=locations):
            if not (root/page).exists():
                files[root/page] = (stage/page).read_bytes()
    return files


def create_marketplace(root, name=None, display_name=None, owner=None, plan=False, message_language=None, locations=None):
    root = safe_path(root)
    url = git_repository(root)
    if (root/'plugin.json').exists():
        raise failure('plugin_not_marketplace', detail='A plugin repository cannot become a marketplace', path=root)
    existing = read(root/'marketplace.json', {})
    name = name or existing.get('name')
    display_name = display_name or existing.get('displayName')
    identity(name, display_name)
    publisher = {'name': owner} if owner else existing.get('owner')
    if not publisher or not publisher.get('name'):
        raise failure('facts_missing', detail='Confirmed marketplace owner is required; Git author is not a publisher decision')
    if existing and (existing['name'] != name or existing['displayName'] != display_name or existing['owner'] != publisher):
        raise failure('identity_differs', detail='Existing marketplace identity conflicts; creation does not migrate it', path=root/'marketplace.json')
    config = existing or {'name': name, 'displayName': display_name, 'owner': publisher, 'plugins': []}
    files = template_files('marketplace', root, locations)
    # Synced skeleton files (manifests/marketplace.sync.json) belong to the skeleton and sync flows: an existing regular
    # file is neither judged nor replaced here, a missing one is created.
    synced = read(given(locations).manifests/'marketplace.sync.json')['files']
    for relative in synced:
        existing_file = root/relative
        if existing_file.is_file() and not existing_file.is_symlink():
            files.pop(existing_file, None)
    files[root/'marketplace.json'] = encode(config)
    files.update(catalog_files(root, config, locations))
    # Keep existing project prose and licensing untouched.
    for lang, filename in (('de', 'README.md'), ('en', 'README.en.md')):  # the start page of a marketplace (R54), once
        if not (root/filename).exists():
            files[root/filename] = marketplace_start_page(lang, filename, display_name, config['plugins'], locations=locations).encode()
    files.update(marketplace_pages(root, config, url, locations))
    ignore, content = ignore_file(root, locations=locations); files[ignore] = content
    if plan:
        return requested('create-marketplace', root, files, [ignore], message_language)
    existing_paths = {str(path) for path in files if path.exists()}
    changed = apply(files, [ignore])
    return {'action': 'create-marketplace', 'changed': changed, 'published': False,
            'result_message': written(root, changed, existing_paths, message_language)}


def checkout_path(base, value):
    path = Path(value).expanduser()
    return Path(os.path.abspath(path if path.is_absolute() else base/path))


def plugin_local_association(plugin_root):
    """The one marketplace a plugin belongs to on this machine: relative path from the ignored local.json, or None.
    Only {"schema_version": 1, "marketplace_path": "<path>"} is supported; the former plugin-side .local/marketplace.json
    is neither read nor migrated."""
    path = plugin_root/LOCAL_FILE
    if not path.exists():
        return None
    local = read(path)
    if (set(local) != {'schema_version', 'marketplace_path'} or type(local['schema_version']) is not int or local['schema_version'] != 1
            or not isinstance(local['marketplace_path'], str) or not local['marketplace_path'].strip()):
        raise failure('unsupported_format', path=path, detail='Unsupported plugin-local association format: only {"schema_version": 1, '
                         '"marketplace_path": "<path>"} is supported (a plugin belongs to exactly one marketplace); '
                         'existing data preserved, no migration')
    return local['marketplace_path']


def market_identity(path):
    config = read(path/'marketplace.json')
    if not isinstance(config.get('name'), str) or not config['name'].strip():
        raise failure('marketplace_unnamed', detail='The marketplace needs a name in marketplace.json to be associated: ' + str(path/'marketplace.json'), path=path)
    return {'name': config['name']}


def plugin_entry(manifest, url):
    return {'name': manifest['name'],
            'displayName': manifest.get('extensions', {}).get('com.openai', {}).get('interface', {}).get('displayName', manifest['name']),
            'description': manifest['description'], 'repository': url + '.git'}


def association_files(plugin_root, market, manifest, new_plugin=False, allow_change=False, locations=None):
    market = safe_path(market)
    git_root(market)
    verifier = module(given(locations).scripts/'verify/__init__.py', 'trusted_verify')
    verifier.marketplace(market)
    market_identity(market)  # the name at the root, checked before any file of this change is written
    config = read(market/'marketplace.json')
    name = manifest['name']
    url = repository_url(manifest['repository'])
    entry = plugin_entry(manifest, url)
    found = False
    for index, old in enumerate(config['plugins']):
        if old.get('name') == name:
            if repository_url(old['repository']) != url:
                raise failure('name_taken', detail='Plugin identity already refers to a different repository', name=name)
            config['plugins'][index] = entry; found = True
        elif old.get('repository') and repository_url(old['repository']) == url:
            raise failure('repository_listed', detail='Repository is already registered with another plugin identity')
    if not found:
        config['plugins'].append(entry)
    for checkout, tracked in ((market, '.local'), (plugin_root, LOCAL_FILE)):
        if git_tracked(checkout, tracked):
            raise failure('private_file_tracked', detail='Local configuration is tracked; review before writing private checkout mappings', path=checkout/tracked)
    previous = plugin_local_association(plugin_root)
    if previous and not allow_change and checkout_path(plugin_root, previous).resolve() != market.resolve():
        raise failure('already_associated', detail='Plugin is already associated with another marketplace (' + previous + '); a plugin belongs to exactly one marketplace, use associate to change it', name=previous)
    local = read(market/'.local/marketplace.json', {})
    sources = local.setdefault('sources', {})
    if name in sources:
        known = checkout_path(market, sources[name])
        if known.resolve() != plugin_root.resolve():
            raise failure('checkout_differs', detail='Existing local checkout differs; review this mapping before replacement', path=market/'.local/marketplace.json')
    sources[name] = os.path.relpath(plugin_root, market)
    relative = os.path.relpath(market, plugin_root)
    files = {market/'marketplace.json': encode(config), market/'.local/marketplace.json': encode(local),
             plugin_root/LOCAL_FILE: encode({'schema_version': 1, 'marketplace_path': relative})}
    files.update(catalog_files(market, config, locations))
    for root, is_plugin in ((market, False), (plugin_root, True)):
        path, content = ignore_file(root, new_plugin=new_plugin and is_plugin, plugin_repo=is_plugin, locations=locations); files[path] = content
    return files


def release_old_marketplace(old, plugin_root, manifest, locations=None):
    """Files that remove exactly this plugin from its previous marketplace checkout (name and repository must match)."""
    git_root(old)
    verifier = module(given(locations).scripts/'verify/__init__.py', 'trusted_verify')
    verifier.marketplace(old)
    if git_tracked(old, '.local'):
        raise failure('private_file_tracked', detail='Local configuration is tracked; review before writing private checkout mappings', path=old/'.local')
    config = read(old/'marketplace.json')
    name, url = manifest['name'], repository_url(manifest['repository'])
    kept = []
    for entry in config['plugins']:
        if entry.get('name') == name:
            if repository_url(entry['repository']) != url:
                raise failure('name_taken', detail='Previous marketplace lists this plugin name for a different repository; review it there first', name=name)
            continue
        kept.append(entry)
    config['plugins'] = kept
    files = {old/'marketplace.json': encode(config)}
    local = read(old/'.local/marketplace.json', {})
    sources = local.get('sources', {})
    if name in sources and checkout_path(old, sources[name]).resolve() == plugin_root.resolve():
        del sources[name]
        files[old/'.local/marketplace.json'] = encode(local)
    files.update(catalog_files(old, config, locations))
    return files


def state_helper():
    """The setup state package (skills/setup/scripts/state), imported from its own folder like its command line does."""
    here = Locations()  # code folders of this plugin, never the data a caller gives
    scripts = here.setup_scripts
    loaded = sys.modules.get('state')
    if loaded is not None and [Path(folder).resolve() for folder in getattr(loaded, '__path__', [])] != [scripts / 'state']:
        for name in [n for n in sys.modules if n == 'state' or n.startswith('state.')]:
            del sys.modules[name]  # another package of that name was imported first: use this plugin's own
    for folder in (scripts, here.scripts):  # the package and the shared messages_base it imports
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    import state
    return state


def check_distribution(root):
    """Name the cause of an unsupported distribution key to the person; the structure check rejects it as well."""
    path = root/'plugin.json'
    extensions = read(path, {}).get('extensions', {})
    other = sorted(key for key in extensions if key.endswith('.distribution') and key != 'io.draftmode.distribution')
    if other:
        raise failure('unsupported_distribution', path=path, key=', '.join(other))


def load_evidence(root, plugin, locations=None):
    """Valid configuration evidence (schema 2) of the running plugin through the central helper, as ValueError."""
    helper = state_helper()
    from state import evidence_files
    try:
        ctx = helper.Context(plugin, source_root=given(locations).data)
        evidence = evidence_files.read_evidence(ctx, root)
    except helper.Conflict as conflict:
        code, facts = helper.messages.classify(conflict, root)
        facts['detail'] = conflict.reason + ' (' + str(conflict.path) + ')'
        raise helper.messages.Failure(code, **facts) from conflict
    return evidence, ctx.kinds


def associate(root, marketplace, repository=None, drop_missing_old=False, plugin=OWNER, plan=False, message_language=None, locations=None):
    """Set or change the one marketplace a plugin belongs to, in one rollback-capable transaction.

    The identity (name, repository) goes into the committed config.json, the path of the checkout into the ignored
    local.json. Nothing is committed, pushed, installed or published."""
    root = safe_path(root); market = safe_path(marketplace)
    origin = git_repository(root, repository)
    if root == market or root.is_relative_to(market) or market.is_relative_to(root):
        raise failure('same_repository', detail='Use separate plugin and marketplace repositories')
    evidence, kinds = load_evidence(root, plugin, locations)
    if evidence is None:
        raise failure('not_configured')
    if not kinds[evidence['kind']]['requires_marketplace']:
        raise failure('not_a_plugin', detail='Only a plugin belongs to a marketplace; this workpackage is configured as ' + evidence['kind'], path=root)
    verifier = module(given(locations).scripts/'verify/__init__.py', 'trusted_verify')
    check_distribution(root)
    verifier.plugin(root, locations)
    manifest = read(root/'plugin.json')
    if repository_url(manifest['repository']) != origin:
        raise failure('identity_differs', detail='Plugin manifest conflicts with Git origin', path=root/'plugin.json')
    if manifest['name'] != evidence['artifact']:
        raise failure('identity_differs', detail='plugin.json carries another name than the configuration evidence (' + evidence['artifact'] + ')', path=root/'plugin.json')
    declared = evidence['marketplace']
    target = market_identity(market)
    same = target['name'] == declared['name']
    previous = plugin_local_association(root)
    old = None
    # the same checkout under a new name (the marketplace was renamed, R24): found through the path the plugin already records
    renamed = (not same) and previous is not None and checkout_path(root, previous).resolve() == market.resolve()
    if renamed:  # the same marketplace under a new name (R24): only the identity in config.json follows, no catalog change
        url = repository_url(manifest['repository'])
        verifier.marketplace(market)
        if not any(e.get('name') == manifest['name'] and e.get('repository') and repository_url(e['repository']) == url
                   for e in read(market/'marketplace.json')['plugins']):
            raise failure('not_listed', detail='The renamed marketplace does not list this plugin (name and repository); it has to be listed there first', path=market)
        files = {root/LOCAL_FILE: encode({'schema_version': 1, 'marketplace_path': os.path.relpath(market, root)})}
    else:
        if not same:  # the plugin leaves its marketplace: the old catalog entry has to go with it
            if previous:
                candidate = checkout_path(root, previous)
                if (candidate/'marketplace.json').is_file() and market_identity(candidate)['name'] == declared['name']:
                    old = candidate
            if old is None and not drop_missing_old:
                raise failure('old_marketplace_missing', detail='The previous marketplace ' + declared['name'] + ' is not available locally, so its catalog entry cannot be removed; '
                                 'restore its checkout at ' + (previous or '(no local path recorded)') + ', or confirm --drop-missing-old to release only the local reference', name=declared['name'])
            if old is not None and (old.resolve() == root.resolve() or old.resolve().is_relative_to(root.resolve())):
                raise failure('same_repository', detail='Use separate plugin and marketplace repositories')
        files = association_files(root, market, manifest, allow_change=True, locations=locations)
        if old is not None:
            files.update(release_old_marketplace(old, root, manifest, locations))
    updated = dict(evidence); updated['marketplace'] = target
    files[root/EVIDENCE_FILE.format(plugin=plugin)] = encode(updated)
    if plan:
        return requested('associate', root, files, list(files), message_language)
    existing_paths = {str(path) for path in files if path.exists()}
    changed = apply(files, list(files))
    return {'action': 'associate', 'changed': changed, 'published': False,
            'result_message': written(root, changed, existing_paths, message_language),
            'from': {'name': declared['name'], 'path': previous},
            'to': {'name': target['name'], 'path': os.path.relpath(market, root)},
            'old_catalog_entry_remains': (not same) and (not renamed) and old is None, 'renamed': renamed,
            'next': 'Committed files changed and are unversioned: config.json of the plugin, marketplace.json and the host catalogs of the marketplaces involved. '
                    'Review, commit and push them in their repositories yourself. Nothing was committed, pushed, installed or published.'}


def complete_skeleton_documentation(stage, title, marketplace=None, texts=None, root=None, locations=None):
    """Replace the scaffold pages of a newly staged repository by the finished skeleton pages of
    templates/skeleton-docs (real Markdown, same layout as templates/); never touches existing user documentation."""
    from documentation import fill_listings, installation_facts, language_policy, page_layout, skill_page, skills_info, template_text, validate, write_generated_pages
    texts = texts or Texts()
    policy = language_policy(stage)
    skills = skills_info(sorted(p.parent for p in (stage/'skills').glob('*/SKILL.md')))
    facts = installation_facts(stage, marketplace=marketplace)
    manifest_path = stage/'docs/documentation.json'
    if facts['url']:
        manifest = read(manifest_path)
        manifest['marketplace_url'] = facts['url']
        manifest_path.write_bytes(encode(manifest))
    for relative, (template, _, language) in page_layout(policy).items():
        if relative.endswith(('/installation.md', '/skills.md', '/concepts.md', '/development.md', '/files.md')):
            continue  # generated below
        text = template_text(template, policy, base=given(locations).templates/'skeleton-docs')
        pending = texts.section('files', language)['not_implemented']
        (stage/relative).parent.mkdir(parents=True, exist_ok=True)
        text = fill_listings(text.replace('{{TITLE}}', title), language, skills, section_text=pending, texts=texts)
        (stage/relative).write_text(text, encoding='utf-8')
    for language in policy['languages']:
        pending = texts.section('files', language)['not_implemented']
        for number, (name, _) in enumerate(skills, 1):
            target = stage/'docs'/language/'skills'/(name + '.md')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(skill_page(name, number, policy, language, base=given(locations).templates/'skeleton-docs', text=pending), encoding='utf-8')
    write_generated_pages(stage, policy, facts, unknown=True, texts=texts, locations=locations)  # a new repository states what is open
    errors = validate(stage)
    if errors:
        raise failure('new_docs_incomplete', detail='Skeleton documentation validation failed: ' + '; '.join(errors), path=root or stage)


def creation_checks(root, market, license_decision=None, locations=None):
    """Read actual output using trusted helpers, without executing target code."""
    from documentation import validate
    from verify import verify
    checks = {}
    for label, target in (('plugin', root), ('marketplace', market)):
        try:
            checks[label] = verify(target, kind=label, locations=locations)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            checks[label] = {'structure_valid': False, 'error': str(exc)}
    try:
        errors = validate(root)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        errors = [str(exc)]
    checks['documentation'] = {'valid': not errors, 'errors': errors}
    checks['status'] = ('passed' if not errors and all(checks[k]['structure_valid']
                        for k in ('plugin', 'marketplace')) else 'needs_attention')
    checks['licensing'] = 'not_assessed; report the separately confirmed decision and actual license files'
    if license_decision is not None:
        from licensing import check
        checks['licensing'] = check(root, license_decision, locations)
        if not checks['licensing']['valid']:
            checks['status'] = 'needs_attention'
    checks['functional_acceptance'] = 'pending'
    checks['tests'] = 'not_run'
    checks['host_acceptance'] = 'not_run'
    return checks


def create_plugin(root, marketplace, *, name=None, display_name=None, description=None, repository=None, author=None, languages=None, default_language=None, skeleton=False, license=None, license_file=None, copyright_year=None, copyright_holder=None, plan=False, message_language=None, locations=None):
    root = safe_path(root)
    if any((root/item).exists() or (root/item).is_symlink() for item in ('plugin.json', 'marketplace.json')):
        raise failure('product_exists', detail='Product already exists; an existing plugin is not created again (associate changes its marketplace)', path=root)
    if not skeleton:
        raise failure('ARGS_INVALID', detail='create --kind plugin supports only --skeleton; skill import is unsupported')
    market = safe_path(marketplace)
    if root == market or root.is_relative_to(market) or market.is_relative_to(root):
        raise failure('same_repository', detail='Use separate plugin and marketplace repositories')
    identity(name, display_name)
    description = description or Texts().neutral('skeleton_description')
    from licensing import plan as license_plan, document
    license_decision = license_plan(root, license, license_file, copyright_year, copyright_holder, locations)
    if not root.exists():
        if plan:
            raise failure('folder_missing', detail='A write-free plan needs the checkout of the plugin; clone it first', path=root)
        url = repository_url(repository)
        root.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'init.templateDir=', 'clone', '--', url + '.git', str(root)], check=True)
    origin = git_repository(root, repository)
    if (root/'plugin.json').exists() or (root/'marketplace.json').exists():
        raise failure('product_exists', detail='Product already exists; an existing plugin is not created again (associate changes its marketplace)', path=root)
    for obsolete in ('.claude/skills', '.agents/skills', '.claude-plugin/marketplace.json', '.agents/plugins/marketplace.json', '.codex-plugin/marketplace.json'):
        if (root/obsolete).exists() or (root/obsolete).is_symlink():
            raise failure('old_layout', detail='Unsupported host-local skill layout: ' + obsolete, path=root)
    if not description or not author:
        raise failure('facts_missing', detail='Confirmed description and publisher required; do not invent product facts')
    from documentation import language_policy
    policy = language_policy(root, languages, default_language)
    languages = policy['languages']
    default_language = policy['default_language']
    # Build in scratch first; inspect all collisions before writing either repository.
    from plugin_audit import scaffold_plugin
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory).resolve()/'plugin'
        stub = Path(directory).resolve()/'source'/name
        stub.mkdir(parents=True)
        (stub/"SKILL.md").write_text((given(locations).templates/'skeleton-skill/entry.md').read_text(encoding='utf-8')
                                     .replace('{{SKILL_NAME}}', name), encoding='utf-8')
        scaffold_plugin(stub, stage, languages, default_language, origin, author, name, locations)
        manifest = read(stage/'plugin.json')
        manifest['description'] = description
        manifest['extensions']['com.openai'] = {'interface': {'displayName': display_name}}
        if license_decision['identifier']:
            manifest['license'] = license_decision['identifier']
            (stage/license_decision['file']).write_bytes(license_decision['content'])
        (stage/'plugin.json').write_bytes(encode(manifest))
        engine = module(given(locations).templates/'plugin/sync/scripts/plugin.py', 'trusted_payload')
        for path, data in engine.repository_files(manifest).items():
            (stage/path).write_bytes(encode(data))
        complete_skeleton_documentation(stage, display_name, market, root=root, locations=locations)
        document(stage, license_decision, locations)
        files = {root/p.relative_to(stage): p.read_bytes() for p in stage.rglob('*') if p.is_file()}
        # Managed skeleton files (common list of the kind manifest) belong to the skeleton and sync flows: an existing
        # regular file is never judged or replaced here, a missing one is created.
        common = json.loads((given(locations).manifests/'plugin.sync.json').read_text(encoding='utf-8'))['files']
        for relative in common:
            existing = root/relative
            if existing.is_file() and not existing.is_symlink():
                files.pop(existing, None)
        # Existing prose and licenses remain canonical; docs action can later merge them.
        for path in list(files):
            if (path.exists() and path not in (root/'docs/architecture.md', root/'docs/prerequisites.md', root/'docs/license.md')
                    and (path.name.startswith('README') or path.is_relative_to(root/'docs'))):
                del files[path]
        association = association_files(root, market, manifest, new_plugin=True, locations=locations)
        files.update(association)
        if plan:
            return requested('create-plugin', root, files, association.keys(), message_language)
        existing_paths = {str(path) for path in files if path.exists()}
        changes = apply(files, association.keys())
        for relative, meta in common.items():  # a managed file created here keeps its executable bit
            if meta['executable'] and str(root/relative) in changes:
                os.chmod(root/relative, 0o755)
    checks = creation_checks(root, market, license_decision, locations)
    next_step = 'Confirm SCOPE.md, implement agreed behavior under skills/, add tests, then run /plugin-manager:review (in Codex: $plugin-manager:review). No functional acceptance is claimed.'
    if checks['status'] != 'passed':
        next_step = 'Resolve the reported creation checks before claiming completion. ' + next_step
    return {'action': 'create-plugin', 'changed': changes, 'repository': origin, 'published': False,
            'result_message': written(root, changes, existing_paths, message_language),
            'implementation_status': 'skeleton', 'checks': checks, 'next': next_step}


def args_root(args):
    return args.get('root') or Path.cwd()


def report_failure(error, action, folder, language, changed):
    """One output for every failure of a command line: the finished message of messages.py on stderr (written unchanged
    to the person), then the technical text after a marker, shown only when the person asks for it."""
    messages = state_helper().messages
    said = messages.explain(action, error, messages.language_for(folder, language), changed, folder=folder)
    print(said['message'], file=sys.stderr)
    print('\n[Technical details, only when the person asks: ' + said['detail'] + ']', file=sys.stderr)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog='Requires Git and Python 3.10+; Make is optional. associate sets or changes the one marketplace of a plugin; the example JSON is only a manual template. No automatic tool installation.')
    sub = parser.add_subparsers(dest='action', required=True)
    create = sub.add_parser('create', help='Create a marketplace or a plugin skeleton (--kind)')
    create.add_argument('--kind', required=True, choices=('marketplace', 'plugin'))
    create.add_argument('--root', type=Path, default=Path.cwd(), help='User project root, never manager installation')
    create.add_argument('--repository')
    create.add_argument('--name'); create.add_argument('--display-name')
    create.add_argument('--owner', help='kind marketplace only')
    create.add_argument('--marketplace', type=Path, help='kind plugin only (required): local checkout of the one marketplace the plugin belongs to')
    create.add_argument('--skeleton', action='store_true', help='kind plugin only: nonfunctional skeleton with pending SCOPE.md; no invented domain content')
    create.add_argument('--description'); create.add_argument('--author')
    create.add_argument('--languages', nargs='+', choices=['de','en'])
    create.add_argument('--default-language', choices=['de','en'])
    create.add_argument('--license', help='kind plugin only, required for new plugins: confirmed identifier, or deferred after explicit user choice')
    create.add_argument('--license-file', type=Path, help='Confirmed complete license text; copied unchanged')
    create.add_argument('--copyright-year', help='Confirmed MIT copyright year or year range')
    create.add_argument('--copyright-holder', help='Confirmed MIT rights holder, never inferred from author')
    associate_parser = sub.add_parser('associate', help='Set or change the one marketplace of a plugin')
    associate_parser.add_argument('--root', type=Path, default=Path.cwd(), help='User project root, never manager installation')
    associate_parser.add_argument('--repository')
    associate_parser.add_argument('--marketplace', type=Path, required=True, help='Local checkout of the one marketplace the plugin belongs to')
    associate_parser.add_argument('--plugin', default=OWNER, help='Running plugin that owns the workpackage evidence')
    associate_parser.add_argument('--drop-missing-old', action='store_true', help='Release only the local reference when the previous marketplace checkout is gone (its catalog entry then remains there)')
    for command in (create, associate_parser):
        command.add_argument('--message-language', choices=('de', 'en'), help='Language of an error message: the language of the person\'s text; default the saved operator language, else English')
        command.add_argument('--changed', choices=('none', 'language'), help='What the failed call already saved before it started (named in the message)')
        command.add_argument('--plan', action='store_true', help='Write-free: answer with the question that names every file the call would write')
    parsed, unknown = parser.parse_known_args()
    args = vars(parsed); action = args.pop('action')
    message_language, changed = args.pop('message_language', None), args.pop('changed', None)
    if unknown:
        parser.error('unrecognized arguments: ' + ' '.join(unknown))
    if action == 'create':
        kind = args.pop('kind')
        plugin_only = ('marketplace', 'skeleton', 'description', 'author', 'languages', 'default_language', 'license',
                       'license_file', 'copyright_year', 'copyright_holder')
        if kind == 'marketplace':
            misplaced = [key for key in plugin_only + ('repository',) if args[key] not in (None, False)]
            if misplaced:
                parser.error('create --kind marketplace does not accept ' + ', '.join('--' + key.replace('_', '-') for key in misplaced))
            for key in plugin_only + ('repository',):
                del args[key]
            action = 'create_marketplace'
        else:
            if args['owner'] is not None:
                parser.error('create --kind plugin does not accept --owner')
            if args['marketplace'] is None:
                parser.error('create --kind plugin requires --marketplace')
            del args['owner']
            action = 'create_plugin'
    try:
        args['message_language'] = state_helper().messages.language_for(args_root(args), message_language)
        result = globals()[action](**args)
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        return report_failure(exc, 'setup', args_root(args), message_language, changed)

if __name__ == '__main__':
    sys.exit(main())

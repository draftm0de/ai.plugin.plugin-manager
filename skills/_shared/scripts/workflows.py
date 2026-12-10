#!/usr/bin/env python3
"""Create separate repositories and associate plugins with their one marketplace. Never commit or publish."""

import contextlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def failure(code, **facts):
    """A failure with a catalogue code (runtime_context.py); still a ValueError."""
    from runtime_context import Failure

    return Failure(code, **facts)


def strict_json(text):
    """Reject ambiguous or non-round-trippable JSON before planning writes."""

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field: " + key)  # caught here
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError("Invalid JSON numeric constant: " + value)  # caught here

    def finite_number(value):
        import math
        from decimal import Decimal

        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Invalid JSON numeric constant: " + value)  # caught here
        if Decimal(value) != Decimal(str(number)):
            raise ValueError("Unsupported JSON numeric precision: " + value)  # caught here
        return number

    return json.loads(
        text, object_pairs_hook=unique, parse_constant=invalid_constant, parse_float=finite_number
    )


def trusted_verify():
    """The verify package of this plugin's shared scripts, which the entry file put on the path (never a target's copy)."""
    import verify

    return verify


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def safe_path(path):
    path = Path(os.path.abspath(Path(path).expanduser()))
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise failure(
            "link_in_path",
            detail="Symlink target requires explicit review: " + str(path),
            path=path,
        )
    return path


def read(path, default=None):
    path = safe_path(path)
    if not path.exists() and default is not None:
        return default
    try:
        value = strict_json(path.read_text())
    except ValueError as exc:
        raise failure("unsupported_format", path=path, detail=str(exc)) from exc
    if not isinstance(value, dict):
        raise failure("unsupported_format", path=path, detail="Expected JSON object: " + str(path))
    return value


def repository_url(value):
    if not isinstance(value, str) or not value.strip():
        raise failure(
            "address_not_plain",
            detail="A GitHub address is needed, for example https://github.com/<owner>/<name>.git",
            address=value,
        )
    value = value.strip().removesuffix(".git")
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", value
    )
    if not match:
        raise failure("address_not_plain", address=value)
    return "https://github.com/" + match[1]


def git(root, *args):
    """Run Git in `root`; returns its output, or None when Git exits with an error. A missing Git is a plain message."""
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except FileNotFoundError:
        raise failure("git_missing") from None
    except subprocess.CalledProcessError:
        return None


def git_root(root):
    """The folder must itself be the root of a Git repository (a marketplace needs no origin)."""
    actual = git(root, "rev-parse", "--show-toplevel")
    if actual is None:
        raise failure("not_a_repository", path=root)
    if Path(actual).resolve() != root.resolve():
        raise failure("inside_repository", path=root, root=actual)


def git_tracked(root, path):
    """Whether Git tracks anything at `path` in the repository at `root`."""
    listing = git(root, "ls-files", "--", path)
    if listing is None:
        raise failure("not_a_repository", path=root)
    return bool(listing)


def suggested_repository(root):
    """The folder name as the suggested repository name in a command, or a placeholder when GitHub would not take it."""
    name = Path(root).resolve().name
    return name if re.fullmatch(r"[A-Za-z0-9_.-]+", name) else "<name>"


def git_repository(root, supplied=None):
    git_root(root)
    configured = git(root, "config", "--get", "remote.origin.url")
    if not configured:
        raise failure("no_origin", path=root, repo=suggested_repository(root))
    origin = repository_url(configured)
    if supplied and repository_url(supplied) != origin:
        raise failure("address_differs", address=supplied, origin=origin)
    return origin


def identity(name, display):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise failure("invalid_name", detail="Technical name is required in lowercase kebab-case")
    if not isinstance(display, str) or not display.strip():
        raise failure(
            "empty_display_name", detail="Display name is required separately from technical name"
        )


def file_mode(path, existed):
    """The mode a written file gets: an existing file keeps its own, a new one the usual mode of this machine."""
    if existed:
        return path.stat().st_mode & 0o777
    return 0o666 & ~usual_umask()


def usual_umask():
    """The permission mask of this machine."""
    mask = os.umask(0)
    os.umask(mask)
    return mask


def written(root, changed, previous, message_language, *, ctx):
    """The finished list of what was written, with paths relative to the folder of the call (R50)."""
    relative = {path: os.path.relpath(path, root) for path in changed}
    return state_helper().messages.write_result(
        updated=[relative[p] for p in changed if p in previous],
        created=[relative[p] for p in changed if p not in previous],
        language=message_language,
        context=ctx,
    )


def requested(action, root, files, replace, message_language, *, ctx):
    """The write-free answer of a --plan call: the question that names every file about to be written (R50)."""
    messages = state_helper().messages
    entries = [
        (os.path.relpath(path, root), "change" if Path(path).exists() else "create")
        for path in apply(files, replace, plan=True)
    ]
    return {
        "action": action,
        "changed": [],
        "published": False,
        "write_request": messages.write_request(entries, message_language, context=ctx),
        "write_declined": messages.write_declined(message_language, context=ctx),
    }


def apply(files, replace=(), plan=False):
    """Preflight the whole change, preserve foreign files, roll back on write failure. With plan nothing is written."""
    previous = {}
    changes = {}
    for path, content in files.items():
        path = safe_path(path)
        if path.exists() and not path.is_file():
            raise failure("wrong_type", detail="Not a regular file: " + str(path), path=path)
        before = path.read_bytes() if path.exists() else None
        if before == content:
            continue
        if before is not None and path not in replace:
            raise failure("existing_differs", path=path)
        previous[path] = before
        changes[path] = content
    if plan:
        return [str(p) for p in changes]
    written, created = [], []
    try:
        for path, content in changes.items():
            missing = []
            for parent in path.parents:
                if parent.exists():
                    break
                missing.append(parent)
            path.parent.mkdir(parents=True, exist_ok=True)
            created.extend(reversed(missing))
            handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
            temp = Path(handle.name)
            try:  # from here on the temporary file goes again, also when writing it fails
                with handle:
                    handle.write(content)
                os.chmod(
                    temp, file_mode(path, previous[path] is not None)
                )  # a temporary file is private; the result is not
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
        for folder in reversed(
            created
        ):  # a folder this call created goes again, an inner one first, when it is empty
            try:
                folder.rmdir()
            except OSError:
                pass
        raise
    return [str(p) for p in changes]


# Rules of the plugin template that only newly generated plugin repositories receive.
PLUGIN_ONLY_IGNORES = frozenset({"/.project/operator.json"})
# Rules every plugin repository needs where the machine-specific marketplace path is stored (never committed).
PLUGIN_REPO_IGNORES = frozenset({"/.project/plugins/*/local.json"})
EVIDENCE_FILE = (
    ".project/plugins/{plugin}/config.json"  # {plugin} is always the running plugin of the context
)
LOCAL_FILE = ".project/plugins/{plugin}/local.json"


def evidence_path(ctx):
    return EVIDENCE_FILE.format(plugin=ctx.plugin)


def local_path(ctx):
    return LOCAL_FILE.format(plugin=ctx.plugin)


def ignore_file(root, new_plugin=False, plugin_repo=False, *, ctx):
    path = safe_path(root / ".gitignore")
    text = (
        path.read_bytes().decode("utf-8") if path.exists() else ""
    )  # bytes: line endings and trailing lines stay as they are
    newline = "\r\n" if "\r\n" in text else "\n"
    for pattern in (ctx.templates / "plugin/seed/gitignore.txt").read_text().splitlines():
        if not pattern or pattern.startswith("#"):
            continue
        if pattern in PLUGIN_ONLY_IGNORES and not new_plugin:
            continue
        if pattern in PLUGIN_REPO_IGNORES and not plugin_repo:
            continue
        if pattern not in [line.rstrip("\r") for line in text.split("\n")]:
            text += ("" if text == "" or text.endswith("\n") else newline) + pattern + newline
    # Evaluate the proposed repository rules with Git before writing either repo.
    # Global excludes must not mask unsafe committed rules on another machine.
    from repository_policy import git as isolated_git

    with tempfile.TemporaryDirectory(prefix="plugin-ignore-") as directory:
        shadow = Path(directory)
        if isolated_git(shadow, "init", "--quiet", "--template=").returncode:
            raise failure(
                "git_check_failed", detail="Cannot evaluate proposed Git ignore rules", path=root
            )
        (shadow / ".gitignore").write_bytes(text.encode("utf-8"))
        nested = safe_path(root / ".local/.gitignore")
        if nested.exists():
            (shadow / ".local").mkdir()
            (shadow / ".local/.gitignore").write_bytes(nested.read_bytes())
        probe = local_path(ctx) if plugin_repo else ".local/marketplace.json"
        result = isolated_git(shadow, "check-ignore", "--no-index", "--", probe)
        if result.returncode not in (0, 1):
            raise failure(
                "git_check_failed", detail="Cannot evaluate proposed Git ignore rules", path=root
            )
        if probe not in result.stdout.splitlines():
            raise failure(
                "ignore_ineffective",
                detail="Ineffective Git ignore rules for "
                + probe
                + " in "
                + str(root)
                + "; review .gitignore and .local/.gitignore before writing associations",
                path=root,
            )
    return path, text.encode()


def catalog_files(root, config, *, ctx):
    engine = module(ctx.templates / "marketplace/sync/scripts/marketplace.py", "catalog_template")
    return {root / path: encode(data) for path, data in engine.expected(root, config).items()}


def template_source(kind, relative, *, ctx):
    """Template file of a kind: synced files live in sync/, files created once in seed/."""
    for part in ("sync", "seed"):
        path = ctx.templates / kind / part / relative
        if path.is_file():
            return path
    raise failure("template_base", detail=f"No template {relative} for kind {kind}")


def template_files(kind, root, *, ctx):
    files = {}
    for part in ("sync", "seed"):
        folder = ctx.templates / kind / part
        files.update(
            {
                root / p.relative_to(folder): p.read_bytes()
                for p in folder.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
        )
    return files


def marketplace_start_page(language, filename, title, plugins, policy=None, *, ctx):
    """The start page a new marketplace receives, in the expected structure; its texts then belong to the person.
    `filename` names the template; with a language policy the links to the counterpart follow it (R54, languages.md)."""
    from documentation import fill_listings, readme_link, template_text

    if policy is None:
        text = (ctx.templates / "documentation/marketplace" / filename).read_text(encoding="utf-8")
    else:
        text = template_text(filename, policy, ctx.templates / "documentation/marketplace", ctx=ctx)
    summary = ctx.texts.section("files", language)["marketplace_summary"]
    listed = [
        (
            entry.get("displayName") or entry["name"],
            entry.get("description", ""),
            readme_link(entry, "marketplace.json"),
        )
        for entry in plugins
    ]
    text = text.replace("{{TITLE}}", title).replace("{{SUMMARY}}", summary)
    return fill_listings(text, language, plugins=listed, ctx=ctx).rstrip("\n") + "\n"


def marketplace_pages(root, config, url, *, ctx):
    """The documentation settings and generated pages a new marketplace lacks, so its start page has no dead links
    (R54). German and English, like the start pages; existing settings and pages are kept. The address of the
    marketplace is recorded once as `marketplace_url`, in a new and in an existing settings file alike (R35)."""
    from documentation import (
        installation_facts,
        language_policy,
        read_manifest,
        write_generated_pages,
    )

    settings = root / "docs/documentation.json"
    files = {}
    with (
        tempfile.TemporaryDirectory() as directory
    ):  # built aside: nothing is written before the whole change is known
        stage = Path(directory).resolve()
        (stage / "marketplace.json").write_bytes(encode(config))
        facts = installation_facts(stage, recorded=url, ctx=ctx)
        if settings.exists():
            policy = language_policy(root)
            manifest = read_manifest(root)
            if facts["url"] and "marketplace_url" not in manifest:
                files[settings] = encode(dict(manifest, marketplace_url=facts["url"]))
        else:
            policy = {"languages": ["de", "en"], "default_language": "de"}
            manifest = {"schema_version": 1, "documentation": policy}
            if facts["url"]:
                manifest["marketplace_url"] = facts["url"]
            files[settings] = encode(manifest)
        for page in write_generated_pages(stage, policy, facts, unknown=True, ctx=ctx):
            if not (root / page).exists():
                files[root / page] = (stage / page).read_bytes()
    return files


def create_marketplace(
    root, name=None, display_name=None, owner=None, plan=False, message_language=None, *, ctx
):
    root = safe_path(root)
    url = git_repository(root)
    if (root / "plugin.json").exists():
        raise failure(
            "plugin_not_marketplace",
            detail="A plugin repository cannot become a marketplace",
            path=root,
        )
    existing = read(root / "marketplace.json", {})
    if existing and not (
        isinstance(existing.get("name"), str)
        and isinstance(existing.get("displayName"), str)
        and isinstance(existing.get("owner"), dict)
        and isinstance(existing.get("plugins"), list)
    ):
        raise failure(
            "unsupported_format",
            path=root / "marketplace.json",
            detail="Unsupported marketplace.json: name, displayName, owner and plugins are required",
        )
    name = name or existing.get("name")
    display_name = display_name or existing.get("displayName")
    identity(name, display_name)
    publisher = {"name": owner} if owner else existing.get("owner")
    if not publisher or not publisher.get("name"):
        raise failure(
            "facts_missing",
            detail="Confirmed marketplace owner is required; Git author is not a publisher decision",
        )
    if existing and (
        existing["name"] != name
        or existing["displayName"] != display_name
        or existing["owner"] != publisher
    ):
        raise failure(
            "identity_differs",
            detail="Existing marketplace identity conflicts; creation does not migrate it",
            path=root / "marketplace.json",
        )
    config = existing or {
        "name": name,
        "displayName": display_name,
        "owner": publisher,
        "plugins": [],
    }
    files = template_files("marketplace", root, ctx=ctx)
    # Synced skeleton files (manifests/marketplace.sync.json) belong to the skeleton and sync flows: an existing regular
    # file is neither judged nor replaced here, a missing one is created.
    synced = read(ctx.manifests / "marketplace.sync.json")["files"]
    for relative in synced:
        existing_file = root / relative
        if existing_file.is_file() and not existing_file.is_symlink():
            files.pop(existing_file, None)
    files[root / "marketplace.json"] = encode(config)
    files.update(catalog_files(root, config, ctx=ctx))
    # Keep existing project prose and licensing untouched.
    from documentation import language_policy

    policy = (
        language_policy(root)
        if (root / "docs/documentation.json").exists()
        else {"languages": ["de", "en"], "default_language": "de"}
    )
    for lang in policy[
        "languages"
    ]:  # the start page of a marketplace (R54), once, for the documentation languages: the default owns README.md
        filename = "README.md" if lang == policy["default_language"] else "README.%s.md" % lang
        if not (root / filename).exists():
            files[root / filename] = marketplace_start_page(
                lang,
                "README.md" if lang == "de" else "README.en.md",
                display_name,
                config["plugins"],
                policy,
                ctx=ctx,
            ).encode()
    pages = marketplace_pages(root, config, url, ctx=ctx)
    files.update(pages)
    ignore, content = ignore_file(root, ctx=ctx)
    files[ignore] = content
    replace = [
        ignore,
        *[path for path in pages if path == root / "docs/documentation.json" and path.exists()],
    ]  # the address is added to an existing file
    if plan:
        return requested("create-marketplace", root, files, replace, message_language, ctx=ctx)
    existing_paths = {str(path) for path in files if path.exists()}
    changed = apply(files, replace)
    return {
        "action": "create-marketplace",
        "changed": changed,
        "published": False,
        "result_message": written(root, changed, existing_paths, message_language, ctx=ctx),
    }


def checkout_path(base, value):
    path = Path(value).expanduser()
    return Path(os.path.abspath(path if path.is_absolute() else base / path))


def plugin_local_association(plugin_root, *, ctx):
    """The one marketplace a plugin belongs to on this machine: relative path from the ignored local.json, or None.
    Only {"schema_version": 1, "marketplace_path": "<path>"} is supported; the former plugin-side .local/marketplace.json
    is neither read nor migrated."""
    path = plugin_root / local_path(ctx)
    if not path.exists():
        return None
    local = read(path)
    if (
        set(local) != {"schema_version", "marketplace_path"}
        or type(local["schema_version"]) is not int
        or local["schema_version"] != 1
        or not isinstance(local["marketplace_path"], str)
        or not local["marketplace_path"].strip()
    ):
        raise failure(
            "unsupported_format",
            path=path,
            detail='Unsupported plugin-local association format: only {"schema_version": 1, '
            '"marketplace_path": "<path>"} is supported (a plugin belongs to exactly one marketplace); '
            "existing data preserved, no migration",
        )
    return local["marketplace_path"]


def market_identity(path):
    if (
        path / "plugin.json"
    ).exists():  # a plugin repository is no marketplace, whatever else it holds (R21)
        raise failure(
            "plugin_not_marketplace",
            detail="A plugin repository cannot become a marketplace",
            path=path,
        )
    if not (path / "marketplace.json").is_file():
        raise failure("marketplace_missing", path=path)
    config = read(path / "marketplace.json")
    if not isinstance(config.get("name"), str) or not config["name"].strip():
        raise failure(
            "marketplace_unnamed",
            detail="The marketplace needs a name in marketplace.json to be associated: "
            + str(path / "marketplace.json"),
            path=path,
        )
    return {"name": config["name"]}


def plugin_entry(manifest, url):
    return {
        "name": manifest["name"],
        "displayName": manifest.get("extensions", {})
        .get("com.openai", {})
        .get("interface", {})
        .get("displayName", manifest["name"]),
        "description": manifest["description"],
        "repository": url + ".git",
    }


def marketplace_local(market):
    """The ignored checkout mapping of a marketplace with its `sources` (plugin name to folder); another form is rejected
    before any write, as `verify` does."""
    path = market / ".local/marketplace.json"
    local = read(path, {})
    sources = local.get("sources", {})
    if not isinstance(sources, dict) or not all(
        isinstance(value, str) and value for value in sources.values()
    ):
        raise failure("LOCAL_SOURCES_INVALID", path=path)
    return local, sources


def association_files(
    plugin_root,
    market,
    manifest,
    new_plugin=False,
    allow_change=False,
    same_marketplace=False,
    *,
    ctx,
):
    market = safe_path(market)
    git_root(market)
    market_identity(
        market
    )  # a marketplace file and a name at the root, checked before any file of this change is written
    verifier = trusted_verify()
    verifier.marketplace(market)
    config = read(market / "marketplace.json")
    name = manifest["name"]
    url = repository_url(manifest["repository"])
    entry = plugin_entry(manifest, url)
    found = False
    for index, old in enumerate(config["plugins"]):
        if old.get("name") == name:
            if repository_url(old["repository"]) != url:
                raise failure(
                    "name_taken",
                    detail="Plugin identity already refers to a different repository",
                    name=name,
                )
            config["plugins"][index] = entry
            found = True
        elif old.get("repository") and repository_url(old["repository"]) == url:
            raise failure(
                "repository_listed",
                detail="Repository is already registered with another plugin identity",
            )
    if not found:
        config["plugins"].append(entry)
    for checkout, tracked in ((market, ".local"), (plugin_root, local_path(ctx))):
        if git_tracked(checkout, tracked):
            raise failure(
                "private_file_tracked",
                detail="Local configuration is tracked; review before writing private checkout mappings",
                path=checkout / tracked,
            )
    previous = plugin_local_association(plugin_root, ctx=ctx)
    if (
        previous
        and not allow_change
        and checkout_path(plugin_root, previous).resolve() != market.resolve()
    ):
        raise failure(
            "already_associated",
            detail="Plugin is already associated with another marketplace ("
            + previous
            + "); a plugin belongs to exactly one marketplace, use associate to change it",
            name=previous,
        )
    local, sources = marketplace_local(market)
    local["sources"] = sources
    if (
        name in sources and not same_marketplace
    ):  # the same marketplace at a moved checkout only gets its path rewritten (R21)
        known = checkout_path(market, sources[name])
        if known.resolve() != plugin_root.resolve():
            raise failure(
                "checkout_differs",
                detail="Existing local checkout differs; review this mapping before replacement",
                path=market / ".local/marketplace.json",
            )
    sources[name] = os.path.relpath(plugin_root, market)
    relative = os.path.relpath(market, plugin_root)
    files = {
        market / "marketplace.json": encode(config),
        market / ".local/marketplace.json": encode(local),
        plugin_root / local_path(ctx): encode({"schema_version": 1, "marketplace_path": relative}),
    }
    files.update(catalog_files(market, config, ctx=ctx))
    for root, is_plugin in ((market, False), (plugin_root, True)):
        path, content = ignore_file(
            root, new_plugin=new_plugin and is_plugin, plugin_repo=is_plugin, ctx=ctx
        )
        files[path] = content
    return files


def release_old_marketplace(old, plugin_root, manifest, *, ctx):
    """Files that remove exactly this plugin from its previous marketplace checkout (name and repository must match)."""
    git_root(old)
    verifier = trusted_verify()
    verifier.marketplace(old)
    if git_tracked(old, ".local"):
        raise failure(
            "private_file_tracked",
            detail="Local configuration is tracked; review before writing private checkout mappings",
            path=old / ".local",
        )
    config = read(old / "marketplace.json")
    name, url = manifest["name"], repository_url(manifest["repository"])
    kept = []
    for entry in config["plugins"]:
        if entry.get("name") == name:
            if repository_url(entry["repository"]) != url:
                raise failure(
                    "name_taken",
                    detail="Previous marketplace lists this plugin name for a different repository; review it there first",
                    name=name,
                )
            continue
        kept.append(entry)
    config["plugins"] = kept
    files = {old / "marketplace.json": encode(config)}
    local, sources = marketplace_local(old)
    if name in sources and checkout_path(old, sources[name]).resolve() == plugin_root.resolve():
        del sources[name]
        files[old / ".local/marketplace.json"] = encode(local)
    files.update(catalog_files(old, config, ctx=ctx))
    return files


def state_helper():
    """The setup state package (skills/setup/scripts/state), imported from its own folder like its command line does."""
    import state

    return state


def check_distribution(root):
    """Name the cause of an unsupported distribution key to the person; the structure check rejects it as well."""
    path = root / "plugin.json"
    extensions = read(path, {}).get("extensions", {})
    other = sorted(
        key
        for key in extensions
        if key.endswith(".distribution") and key != "io.draftmode.distribution"
    )
    if other:
        raise failure("unsupported_distribution", path=path, key=", ".join(other))


def load_evidence(root, *, ctx):
    """Valid configuration evidence (schema 2) of the running plugin through the central helper; a failure carries its code."""
    helper = state_helper()
    from state import evidence_files

    setup = helper.Context(ctx, ctx.plugin)
    return evidence_files.read_evidence(setup, root), setup.kinds


def recorded_address(plugin_root, market):
    """The settings file of the documentation with the address of the marketplace a plugin moves to: the recorded address of
    the old one is replaced by the origin of the new checkout, or removed when that has none, so that `docs` states it as open
    (R35). A repository without settings or without a recorded address stays as it is."""
    from documentation import origin_of, read_manifest

    manifest = read_manifest(plugin_root)
    if not manifest or "marketplace_url" not in manifest:
        return {}
    updated = dict(manifest)
    url = origin_of(market)
    if url:
        updated["marketplace_url"] = url
    else:
        del updated["marketplace_url"]
    return {} if updated == manifest else {plugin_root / "docs/documentation.json": encode(updated)}


def associate(
    root,
    marketplace,
    repository=None,
    drop_missing_old=False,
    plan=False,
    message_language=None,
    *,
    ctx,
):
    """Set or change the one marketplace a plugin belongs to, in one rollback-capable transaction.

    The identity (name, repository) goes into the committed config.json, the path of the checkout into the ignored
    local.json. Nothing is committed, pushed, installed or published."""
    root = safe_path(root)
    market = safe_path(marketplace)
    origin = git_repository(root, repository)
    if root == market or root.is_relative_to(market) or market.is_relative_to(root):
        raise failure("same_repository", detail="Use separate plugin and marketplace repositories")
    evidence, kinds = load_evidence(root, ctx=ctx)
    if evidence is None:
        raise failure("not_configured")
    if not kinds[evidence["kind"]]["requires_marketplace"]:
        raise failure(
            "not_a_plugin",
            detail="Only a plugin belongs to a marketplace; this workpackage is configured as "
            + evidence["kind"],
            path=root,
        )
    verifier = trusted_verify()
    check_distribution(root)
    verifier.plugin(root, ctx=ctx)
    manifest = read(root / "plugin.json")
    if repository_url(manifest["repository"]) != origin:
        raise failure(
            "identity_differs",
            detail="Plugin manifest conflicts with Git origin",
            path=root / "plugin.json",
        )
    if manifest["name"] != evidence["artifact"]:
        raise failure(
            "identity_differs",
            detail="plugin.json carries another name than the configuration evidence ("
            + evidence["artifact"]
            + ")",
            path=root / "plugin.json",
        )
    declared = evidence["marketplace"]
    target = market_identity(market)
    same = target["name"] == declared["name"]
    previous = plugin_local_association(root, ctx=ctx)
    old = None
    # the same checkout under a new name (the marketplace was renamed, R24): found through the path the plugin already records
    renamed = (
        (not same)
        and previous is not None
        and checkout_path(root, previous).resolve() == market.resolve()
    )
    if renamed:  # the same marketplace under a new name (R24): only the identity in config.json follows, no catalog change
        url = repository_url(manifest["repository"])
        verifier.marketplace(market)
        if not any(
            e.get("name") == manifest["name"]
            and e.get("repository")
            and repository_url(e["repository"]) == url
            for e in read(market / "marketplace.json")["plugins"]
        ):
            raise failure(
                "not_listed",
                detail="The renamed marketplace does not list this plugin (name and repository); it has to be listed there first",
                path=market,
            )
        if git_tracked(root, local_path(ctx)):
            raise failure(
                "private_file_tracked",
                detail="Local configuration is tracked; review before writing private checkout mappings",
                path=root / local_path(ctx),
            )
        files = {
            root / local_path(ctx): encode(
                {"schema_version": 1, "marketplace_path": os.path.relpath(market, root)}
            )
        }
        path, content = ignore_file(root, plugin_repo=True, ctx=ctx)
        files[path] = content
    else:
        if not same:  # the plugin leaves its marketplace: the old catalog entry has to go with it
            if previous:
                candidate = checkout_path(root, previous)
                if (candidate / "marketplace.json").is_file() and market_identity(candidate)[
                    "name"
                ] == declared["name"]:
                    old = candidate
            if old is None and not drop_missing_old:
                raise failure(
                    "old_marketplace_missing",
                    detail="The previous marketplace "
                    + declared["name"]
                    + " is not available locally, so its catalog entry cannot be removed; "
                    "restore its checkout at "
                    + (previous or "(no local path recorded)")
                    + ", or confirm --drop-missing-old to release only the local reference",
                    name=declared["name"],
                )
            if old is not None and (
                old.resolve() == root.resolve() or old.resolve().is_relative_to(root.resolve())
            ):
                raise failure(
                    "same_repository", detail="Use separate plugin and marketplace repositories"
                )
        files = association_files(
            root, market, manifest, allow_change=True, same_marketplace=same, ctx=ctx
        )
        if old is not None:
            files.update(release_old_marketplace(old, root, manifest, ctx=ctx))
        if not same:
            files.update(recorded_address(root, market))
    updated = dict(evidence)
    updated["marketplace"] = target
    files[root / evidence_path(ctx)] = encode(updated)
    if plan:
        return requested("associate", root, files, list(files), message_language, ctx=ctx)
    existing_paths = {str(path) for path in files if path.exists()}
    changed = apply(files, list(files))
    language = state_helper().messages.language_for(root, message_language)
    unversioned = {str(root / local_path(ctx)), str(market / ".local/marketplace.json")} | (
        {str(old / ".local/marketplace.json")} if old is not None else set()
    )
    texts = ctx.texts.section("generator", language)
    return {
        "action": "associate",
        "changed": changed,
        "published": False,
        "result_message": written(root, changed, existing_paths, message_language, ctx=ctx),
        "from": {"name": declared["name"], "path": previous},
        "to": {"name": target["name"], "path": os.path.relpath(market, root)},
        "old_catalog_entry_remains": (not same) and (not renamed) and old is None,
        "old_catalog_entry": (
            {"marketplace": declared["name"], "plugin": manifest["name"]}
            if (not same) and (not renamed) and old is None
            else None
        ),
        "renamed": renamed,
        "next": texts["associate_next"]
        if any(str(path) not in unversioned for path in changed)
        else texts["associate_next_local"],
    }


def complete_skeleton_documentation(stage, title, marketplace=None, root=None, *, ctx):
    """Replace the scaffold pages of a newly staged repository by the finished skeleton pages of
    templates/skeleton-docs (real Markdown, same layout as templates/); never touches existing user documentation."""
    from documentation import (
        fill_listings,
        installation_facts,
        language_policy,
        page_layout,
        skill_page,
        skills_info,
        template_text,
        texts_of,
        validate,
        write_generated_pages,
    )

    policy = language_policy(stage)
    skills = skills_info(sorted(p.parent for p in (stage / "skills").glob("*/SKILL.md")))
    facts = installation_facts(stage, marketplace=marketplace, ctx=ctx)
    manifest_path = stage / "docs/documentation.json"
    if facts["url"]:
        manifest = read(manifest_path)
        manifest["marketplace_url"] = facts["url"]
        manifest_path.write_bytes(encode(manifest))
    for relative, (template, _, language) in page_layout(policy).items():
        if relative.endswith(
            ("/installation.md", "/skills.md", "/concepts.md", "/development.md", "/files.md")
        ):
            continue  # generated below
        text = template_text(template, policy, base=ctx.templates / "skeleton-docs", ctx=ctx)
        pending = ctx.texts.section("files", language)["not_implemented"]
        (stage / relative).parent.mkdir(parents=True, exist_ok=True)
        text = fill_listings(
            text.replace("{{TITLE}}", title), language, skills, section_text=pending, ctx=ctx
        )
        (stage / relative).write_text(text, encoding="utf-8")
    for language in policy["languages"]:
        pending = ctx.texts.section("files", language)["not_implemented"]
        for number, (name, _) in enumerate(skills, 1):
            target = stage / "docs" / language / "skills" / (name + ".md")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                skill_page(
                    name,
                    number,
                    policy,
                    language,
                    base=ctx.templates / "skeleton-docs",
                    text=pending,
                    ctx=ctx,
                ),
                encoding="utf-8",
            )
    write_generated_pages(
        stage, policy, facts, unknown=True, ctx=ctx
    )  # a new repository states what is open
    errors = validate(stage, texts=texts_of("setup", ctx=ctx))
    if errors:
        raise failure(
            "new_docs_incomplete",
            detail="Skeleton documentation validation failed: " + "; ".join(errors),
            path=root or stage,
        )


def creation_checks(root, market, license_decision=None, message_language=None, *, ctx):
    """Read actual output using trusted helpers, without executing target code."""
    import messages_base
    from documentation import texts_of, validate
    from verify import verify

    language = state_helper().messages.language_for(root, message_language)

    def said(
        exc,
    ):  # a failure of a check as its finished message in the language of the person; anything else is not known
        raised = exc if isinstance(exc, messages_base.Failure) else messages_base.Failure("UNKNOWN")
        return messages_base.failure_message(
            ctx.texts, raised, language, ctx.plugin, "setup", changed="created"
        )  # the checks run after the writes

    checks = {}
    for label, target in (("plugin", root), ("marketplace", market)):
        try:
            checks[label] = verify(target, kind=label, ctx=ctx, language=language)
        except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
            checks[label] = {"structure_valid": False, "error": said(exc)}
    try:
        errors = validate(root, language, texts=texts_of("setup", ctx=ctx))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        errors = [said(exc)]
    checks["documentation"] = {"valid": not errors, "errors": errors}
    checks["status"] = (
        "passed"
        if not errors and all(checks[k]["structure_valid"] for k in ("plugin", "marketplace"))
        else "needs_attention"
    )
    checks["licensing"] = ctx.texts.section("generator", language)["licensing_not_assessed"]
    if license_decision is not None:
        from licensing import check

        checks["licensing"] = check(root, license_decision, language, ctx=ctx)
        if not checks["licensing"]["valid"]:
            checks["status"] = "needs_attention"
    checks["functional_acceptance"] = "pending"
    checks["tests"] = "not_run"
    checks["host_acceptance"] = "not_run"
    return checks


def clone(address, root):
    """Clone into the new folder `root`. A failed clone takes back the parent folders this call created for it; where one
    cannot be removed, the message says that it is not known whether anything changed (R26)."""
    import messages_base

    missing = []  # the parents that do not exist yet, an inner one first
    for parent in root.parents:
        if parent.exists():
            break
        missing.append(parent)
    try:
        root.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                [
                    "git",
                    "-c",
                    "core.hooksPath=/dev/null",
                    "-c",
                    "init.templateDir=",
                    "clone",
                    "--",
                    address,
                    str(root),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            raise failure("git_missing") from None
        except subprocess.CalledProcessError:
            raise failure("clone_failed", address=address) from None
    except Exception as exc:
        for folder in missing:
            try:
                folder.rmdir()
            except OSError:
                pass
        if isinstance(exc, messages_base.Failure) and any(folder.exists() for folder in missing):
            exc.facts["unsure"] = True
        raise


@contextlib.contextmanager
def naming_the_clone(cloned):
    """After a clone every failure says that the clone stays, unless it already says that this is not known (R26). The block
    sets `writing` of the given state before its first write: from then on an unexpected error also says that it is not known
    what else was changed."""
    import messages_base

    state = {"writing": False}
    try:
        yield state
    except Exception as exc:
        if not cloned:
            raise
        raised = exc if isinstance(exc, messages_base.Failure) else failure("UNKNOWN")
        if not raised.facts.get("unsure") and raised.facts.get("changed") in (None, "none"):
            unforeseen = state["writing"] and raised.code == "UNKNOWN"
            raised.facts["changed"] = "cloned_unsure" if unforeseen else "cloned"
        if raised is exc:
            raise
        raise raised from exc


def create_plugin(
    root,
    marketplace,
    *,
    name=None,
    display_name=None,
    description=None,
    repository=None,
    author=None,
    languages=None,
    default_language=None,
    skeleton=False,
    license=None,
    license_file=None,
    copyright_year=None,
    copyright_holder=None,
    plan=False,
    message_language=None,
    ctx,
):
    import messages_base

    root = safe_path(root)
    for item, code in (
        ("plugin.json", "product_exists"),
        ("marketplace.json", "marketplace_in_plugin_folder"),
    ):
        if (root / item).exists() or (root / item).is_symlink():
            raise failure(
                code,
                detail="Product already exists; an existing plugin is not created again (associate changes its marketplace)",
                path=root / item,
            )
    if not skeleton:
        raise failure(
            "ARGS_INVALID",
            detail="create --kind plugin supports only --skeleton; skill import is unsupported",
        )
    market = safe_path(marketplace)
    if root == market or root.is_relative_to(market) or market.is_relative_to(root):
        raise failure("same_repository", detail="Use separate plugin and marketplace repositories")
    identity(name, display_name)
    description = (
        description
        or ctx.texts.section(
            "generator", state_helper().messages.language_for(root, message_language)
        )["skeleton_description"]
    )
    if not author:  # the facts are checked before the first write, the clone included
        raise failure(
            "facts_missing", detail="Confirmed publisher required; do not invent product facts"
        )
    from licensing import document
    from licensing import plan as license_plan

    license_decision = license_plan(
        root, license, license_file, copyright_year, copyright_holder, ctx=ctx
    )
    cloned = not root.exists()
    if cloned:
        if plan:
            raise failure(
                "folder_missing",
                detail="A write-free plan needs the checkout of the plugin; clone it first",
                path=root,
            )
        from documentation import language_policy

        language_policy(
            root, languages, default_language
        )  # the documentation languages are a fact of the call: missing ones stop before the clone
        url = repository_url(repository)
        clone(url + ".git", root)
    with naming_the_clone(cloned) as progress:
        if cloned:  # what came with the clone is judged first
            # A product that came with the clone is refused before the license is decided again.
            for item, code in (
                ("plugin.json", "product_exists"),
                ("marketplace.json", "marketplace_in_plugin_folder"),
            ):
                if (root / item).exists():
                    raise failure(
                        code,
                        detail="Product already exists; an existing plugin is not created again (associate changes its marketplace)",
                        path=root / item,
                    )
            # A license file that came with the clone counts like one in an existing folder: decide again before any write.
            license_decision = license_plan(
                root, license, license_file, copyright_year, copyright_holder, ctx=ctx
            )
        origin = git_repository(root, repository)
        for obsolete in (
            ".claude/skills",
            ".agents/skills",
            ".claude-plugin/marketplace.json",
            ".agents/plugins/marketplace.json",
            ".codex-plugin/marketplace.json",
        ):
            if (root / obsolete).exists() or (root / obsolete).is_symlink():
                raise failure(
                    "old_layout",
                    detail="Unsupported host-local skill layout: " + obsolete,
                    path=root,
                )
        from documentation import language_policy

        policy = language_policy(root, languages, default_language)
        languages = policy["languages"]
        default_language = policy["default_language"]
        # Build in scratch first; inspect all collisions before writing either repository.
        from plugin_audit import scaffold_plugin

        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory).resolve() / "plugin"
            stub = Path(directory).resolve() / "source" / name
            stub.mkdir(parents=True)
            (stub / "SKILL.md").write_text(
                (ctx.templates / "skeleton-skill/entry.md")
                .read_text(encoding="utf-8")
                .replace("{{SKILL_NAME}}", name),
                encoding="utf-8",
            )
            scaffold_plugin(
                stub, stage, languages, default_language, origin, author, name, description, ctx=ctx
            )
            manifest = read(stage / "plugin.json")
            manifest["description"] = description
            manifest["extensions"]["com.openai"] = {"interface": {"displayName": display_name}}
            if license_decision["identifier"]:
                manifest["license"] = license_decision["identifier"]
                (stage / license_decision["file"]).write_bytes(license_decision["content"])
            (stage / "plugin.json").write_bytes(encode(manifest))
            engine = module(ctx.templates / "plugin/sync/scripts/plugin.py", "trusted_payload")
            for path, data in engine.repository_files(manifest).items():
                (stage / path).write_bytes(encode(data))
            complete_skeleton_documentation(stage, display_name, market, root=root, ctx=ctx)
            document(stage, license_decision, ctx=ctx)
            files = {
                root / p.relative_to(stage): p.read_bytes() for p in stage.rglob("*") if p.is_file()
            }
            # Managed skeleton files (common list of the kind manifest) belong to the skeleton and sync flows: an existing
            # regular file is never judged or replaced here, a missing one is created.
            common = json.loads((ctx.manifests / "plugin.sync.json").read_text(encoding="utf-8"))[
                "files"
            ]
            for relative in common:
                existing = root / relative
                if existing.is_file() and not existing.is_symlink():
                    files.pop(existing, None)
            # Existing prose and licenses remain canonical; docs action can later merge them.
            for path in list(files):
                if (
                    path.exists()
                    and path
                    not in (
                        root / "docs/architecture.md",
                        root / "docs/prerequisites.md",
                        root / "docs/license.md",
                    )
                    and (path.name.startswith("README") or path.is_relative_to(root / "docs"))
                ):
                    del files[path]
            association = association_files(root, market, manifest, new_plugin=True, ctx=ctx)
            files.update(association)
            if plan:
                return requested(
                    "create-plugin", root, files, association.keys(), message_language, ctx=ctx
                )
            existing_paths = {str(path) for path in files if path.exists()}
            progress["writing"] = True
            changes = apply(files, association.keys())
            for (
                relative,
                meta,
            ) in common.items():  # a managed file created here keeps its executable bit
                if meta["executable"] and str(root / relative) in changes:
                    os.chmod(
                        root / relative, 0o777 & ~usual_umask()
                    )  # the usual mode of this machine, executable
    checks = creation_checks(root, market, license_decision, message_language, ctx=ctx)
    words = ctx.texts.section(
        "generator", state_helper().messages.language_for(root, message_language)
    )
    next_step = words["create_next"].format(plugin=ctx.plugin)
    result = {
        "action": "create-plugin",
        "changed": changes,
        "repository": origin,
        "published": False,
        "result_message": written(root, changes, existing_paths, message_language, ctx=ctx),
        "implementation_status": "skeleton",
        "checks": checks,
        "next": next_step,
    }
    if checks["status"] != "passed":
        result["next"] = words["create_attention"] + next_step
        areas = [
            words[key]
            for key, ok in (
                ("area_plugin", checks["plugin"]["structure_valid"]),
                ("area_marketplace", checks["marketplace"]["structure_valid"]),
                ("area_documentation", checks["documentation"]["valid"]),
                (
                    "area_licensing",
                    not isinstance(checks["licensing"], dict) or checks["licensing"]["valid"],
                ),
            )
            if not ok
        ]
        result["attention_message"] = messages_base.failure_message(
            ctx.texts,
            failure(
                "checks_need_attention",
                path=root,
                file=root / "plugin.json",
                areas=", ".join(areas),
            ),
            state_helper().messages.language_for(root, message_language),
            ctx.plugin,
            "setup",
            changed="created",
        )
    return result


def args_root(args):
    return args.get("root") or Path.cwd()


def license_plugin(
    root, license, license_file, copyright_year, copyright_holder, message_language=None, *, ctx
):
    """Give a plugin that exists without a license the chosen one (R6): the license file, the identifier in its
    manifests and, when missing, the record docs/license.md. A license that is there is never replaced."""
    from licensing import plan as license_plan
    from licensing import record

    root = safe_path(root)
    if root.resolve() == ctx.manager_root:
        raise failure("manager_target", path=root)
    manifest = safe_path(root / "plugin.json")
    if not manifest.is_file():
        raise failure("no_plugin_repository", path=root)
    decision = license_plan(root, license, license_file, copyright_year, copyright_holder, ctx=ctx)
    if not decision["identifier"]:  # a deferred decision writes nothing: there is nothing to call
        raise failure("license_missing")
    files = {root / decision["file"]: decision["content"]}
    for path in (
        manifest,
        root / ".claude-plugin/plugin.json",
        root / ".codex-plugin/plugin.json",
    ):
        if not safe_path(path).is_file():
            continue
        data = read(path)
        if data.get("license") not in (None, decision["identifier"]):
            raise failure("license_conflict", path=path)
        if "license" not in data:
            files[path] = encode(dict(data, license=decision["identifier"]))
    replace = set(files) - {root / decision["file"]}
    page = safe_path(root / "docs/license.md")
    if not page.exists():
        files[page] = record(decision, ctx=ctx).encode("utf-8")
    changed = apply(files, replace)
    language = state_helper().messages.language_for(root, message_language)
    return {
        "action": "license",
        "license": decision["identifier"],
        "changed": changed,
        "published": False,
        "result_message": written(
            root, changed, {str(path) for path in replace}, language, ctx=ctx
        ),
    }


def add_arguments(parser):
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("create", help="Create a marketplace or a plugin skeleton (--kind)")
    create.add_argument("--kind", required=True, choices=("marketplace", "plugin"))
    create.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="User project root, never manager installation",
    )
    create.add_argument("--repository")
    create.add_argument("--name")
    create.add_argument("--display-name")
    create.add_argument("--owner", help="kind marketplace only")
    create.add_argument(
        "--marketplace",
        type=Path,
        help="kind plugin only (required): local checkout of the one marketplace the plugin belongs to",
    )
    create.add_argument(
        "--skeleton",
        action="store_true",
        help="kind plugin only: nonfunctional skeleton with pending SCOPE.md; no invented domain content",
    )
    create.add_argument("--description")
    create.add_argument("--author")
    create.add_argument("--languages", nargs="+", choices=["de", "en"])
    create.add_argument("--default-language", choices=["de", "en"])
    create.add_argument(
        "--license",
        help="kind plugin only, required for new plugins: confirmed identifier, or deferred after explicit user choice",
    )
    create.add_argument(
        "--license-file", type=Path, help="Confirmed complete license text; copied unchanged"
    )
    create.add_argument("--copyright-year", help="Confirmed MIT copyright year or year range")
    create.add_argument(
        "--copyright-holder", help="Confirmed MIT rights holder, never inferred from author"
    )
    associate_parser = sub.add_parser(
        "associate", help="Set or change the one marketplace of a plugin"
    )
    associate_parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="User project root, never manager installation",
    )
    associate_parser.add_argument("--repository")
    associate_parser.add_argument(
        "--marketplace",
        type=Path,
        required=True,
        help="Local checkout of the one marketplace the plugin belongs to",
    )
    associate_parser.add_argument(
        "--drop-missing-old",
        action="store_true",
        help="Release only the local reference when the previous marketplace checkout is gone (its catalog entry then remains there)",
    )
    license_parser = sub.add_parser("license", help="Add a license to a plugin that has none")
    license_parser.add_argument("--root", type=Path, default=Path.cwd(), help="The plugin")
    license_parser.add_argument("--license", required=True, help="Confirmed identifier")
    license_parser.add_argument(
        "--license-file", type=Path, help="Confirmed complete license text; copied unchanged"
    )
    license_parser.add_argument("--copyright-year", help="Confirmed MIT copyright year or range")
    license_parser.add_argument("--copyright-holder", help="Confirmed MIT rights holder")
    for command in (create, associate_parser):
        command.add_argument(
            "--changed",
            choices=("none", "language"),
            help="What the failed call already saved before it started (a fact of the failure message)",
        )
        command.add_argument(
            "--plan",
            action="store_true",
            help="Write-free: answer with the question that names every file the call would write",
        )


def operate(parsed, language, out, *, ctx):
    from runtime_context import Failure

    args = {
        key: value
        for key, value in vars(parsed).items()
        if key not in ("message_language", "changed")
    }
    action = args.pop("action")
    if action == "license":
        action = "license_plugin"
    if action == "create":
        kind = args.pop("kind")
        plugin_only = (
            "marketplace",
            "skeleton",
            "description",
            "author",
            "languages",
            "default_language",
            "license",
            "license_file",
            "copyright_year",
            "copyright_holder",
        )
        if kind == "marketplace":
            if any(args[key] not in (None, False) for key in plugin_only + ("repository",)):
                raise Failure("ARGS_INVALID")  # an argument of the other kind
            for key in plugin_only + ("repository",):
                del args[key]
            action = "create_marketplace"
        else:
            if args["owner"] is not None or args["marketplace"] is None:
                raise Failure("ARGS_INVALID")
            del args["owner"]
            action = "create_plugin"
    args["message_language"] = language
    print(json.dumps(globals()[action](**args, ctx=ctx), ensure_ascii=False, indent=2))


def main(argv, ctx):
    import messages_base

    return messages_base.run(
        "setup",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda parsed, language, out: operate(parsed, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda parsed: state_helper().messages.saved_language(
            args_root(vars(parsed))
        ),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent / "verify"))
    from runtime_context import resolve

    sys.path.insert(
        1, str(Path(__file__).resolve().parents[2] / "setup/scripts")
    )  # the entry file makes the setup package (state) importable
    sys.exit(main(sys.argv[1:], resolve(__file__)))

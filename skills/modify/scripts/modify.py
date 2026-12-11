"""Change what a plugin or marketplace repository states about itself (R24): name, display name, description.

The repository needs no setup: the kind comes from its files, never from the call. All files of one change are
written in one rollback-capable transaction. Nothing is committed, pushed, installed or published, and no
documentation or tests are rewritten. The shared generator library is imported from skills/_shared/scripts."""

import json
import os
import re
import sys
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def check_values(name, display_name, description):
    import repo

    if name is not None and not NAME.fullmatch(name):
        raise repo.failure("invalid_name")
    if display_name is not None and not display_name.strip():
        raise repo.failure("empty_display_name")
    if description is not None and not description.strip():
        raise repo.failure("empty_description")


def modify(
    root,
    *,
    name=None,
    display_name=None,
    description=None,
    marketplace=None,
    dry_run=False,
    message_language=None,
    ctx,
):
    """Change name, display name and/or description. A dry run answers with the question that names every file
    (write_request, as the generators do); the writing run lists what it wrote (result_message)."""
    import repo

    language = repo.language_for(root, message_language)
    values = {
        "name": name,
        "display_name": display_name,
        "description": description,
        "marketplace": marketplace,
        "language": language,
        "ctx": ctx,
    }
    planned = change(root, dry_run=True, **values)
    paths = planned["would_change"]
    if dry_run:
        entries = [
            (
                os.path.relpath(path, repo.safe_path(root)),
                "change" if Path(path).exists() else "create",
            )
            for path in paths
        ]
        return dict(
            planned,
            write_request=repo.write_request(entries, language, context=ctx),
            write_declined=repo.write_declined(language, context=ctx, skill="modify"),
        )
    existing = {path for path in paths if Path(path).exists()}
    done = change(root, dry_run=False, **values)
    return dict(
        done,
        result_message=repo.written(
            repo.safe_path(root), done["changed"], existing, language, ctx=ctx
        ),
    )


def change(
    root,
    *,
    name=None,
    display_name=None,
    description=None,
    marketplace=None,
    language="en",
    dry_run=False,
    ctx,
):
    """Change name, display name and/or description of the plugin or marketplace at `root`.
    dry_run writes nothing and lists the files that would change (`would_change`), to show the consequences first."""
    import repo

    check_values(name, display_name, description)
    if name is None and display_name is None and description is None:
        raise repo.failure("nothing_to_change")
    root = repo.safe_path(root)
    if root.resolve() == ctx.plugin_root:
        raise repo.failure("manager_target", path=root)
    if kind_from_files(root) == "plugin":
        return modify_plugin(
            root,
            name,
            display_name,
            description,
            language,
            dry_run,
            marketplace=marketplace,
            ctx=ctx,
        )
    return modify_marketplace(
        root, name, display_name, description, language, dry_run, ctx=ctx
    )


def kind_from_files(root):
    """marketplace.json without plugin.json is a marketplace, a plugin.json is a plugin (as `docs` decides)."""
    import repo

    if (root / "plugin.json").is_file():
        return "plugin"
    if (root / "marketplace.json").is_file():
        return "marketplace"
    raise repo.failure("no_plugin_repository", path=root)


def write(files, dry_run):
    """(changed, pending): the files written now and the files whose bytes differ. A dry run writes nothing."""
    import repo

    pending = [
        str(path)
        for path, content in files.items()
        if not path.exists() or path.read_bytes() != content
    ]
    return ([], pending) if dry_run else (repo.apply(files, list(files)), pending)


def display_name_of(manifest):
    return (
        manifest.get("extensions", {})
        .get("com.openai", {})
        .get("interface", {})
        .get("displayName", manifest["name"])
    )


def available_marketplace(root, manifest, given):
    """The marketplace checkout of the plugin in the folder the person gave, or None. A folder that does not carry the
    name plugin.json states is refused."""
    import repo
    from documentation import named_marketplace

    if given is None:
        return None
    candidate = repo.checkout_path(root, given)
    if not (candidate / "marketplace.json").is_file():
        raise repo.failure("marketplace_missing", path=candidate)
    wanted = named_marketplace(manifest).get("name")
    if wanted and repo.market_identity(candidate)["name"] != wanted:
        raise repo.failure("checkout_differs", path=candidate)
    return candidate


def structure_checked(check, root):
    """Runs a structure check of the repository; what it reports as a free text becomes the coded failure `structure_invalid`."""
    import repo

    try:
        check()
    except ValueError as exc:
        if hasattr(exc, "code"):
            raise
        raise repo.failure("structure_invalid", path=root) from exc


def modify_plugin(
    root,
    name,
    display_name,
    description,
    language,
    dry_run=False,
    *,
    marketplace=None,
    ctx,
):
    import repo

    verifier = repo.trusted_verify()
    repo.check_distribution(root)
    # only the structure: a plugin that was never set up has none of the managed standards
    structure_checked(lambda: verifier.structure.plugin(root), root)
    manifest = repo.read(root / "plugin.json")
    new = json.loads(json.dumps(manifest))
    if name is not None:
        new["name"] = name
    if display_name is not None:
        new.setdefault("extensions", {}).setdefault("com.openai", {}).setdefault(
            "interface", {}
        )["displayName"] = display_name
    if description is not None:
        new["description"] = description
    values_changed = new != manifest
    files = {
        root / "plugin.json": repo.encode(new),
        root / ".claude-plugin/plugin.json": repo.encode(repo.claude_manifest(new)),
    }
    market = available_marketplace(root, manifest, marketplace)
    if market is not None and "repository" not in new:
        market = None  # the catalog entry is found by name and repository
    if market is not None:
        files.update(catalog_update(root, market, manifest, new, ctx=ctx))
    changed, pending = write(files, dry_run)
    words = ctx.texts.section("modify", language)
    notes = (
        [words["docs_note"].format(plugin=ctx.plugin), words["publish_note"]]
        if pending
        else []
    )
    remains = market is None and values_changed
    if remains:
        notes.insert(0, words["catalog_remains"])
    return {
        "action": "modify",
        "kind": "plugin",
        "dry_run": dry_run,
        "changed": changed,
        "would_change": pending,
        "published": False,
        "from": {
            "name": manifest["name"],
            "displayName": display_name_of(manifest),
            "description": manifest["description"],
        },
        "to": {
            "name": new["name"],
            "displayName": display_name_of(new),
            "description": new["description"],
        },
        "catalog_entry_remains": remains,
        "affected_plugins": [],
        "follow_up": notes,
    }


def catalog_update(root, market, old, new, *, ctx):
    """Files that carry the changed identity into the catalog entry of the plugin and the local checkout mapping."""
    import repo

    verifier = repo.trusted_verify()
    structure_checked(lambda: verifier.marketplace(market), market)
    if repo.git_tracked(market, ".local"):
        raise repo.failure(
            "private_file_tracked",
            detail="Local configuration is tracked; review before writing private checkout mappings",
            path=market / ".local",
        )
    url = repo.repository_url(new["repository"])
    config = repo.read(market / "marketplace.json")
    entries, found = [], False
    for entry in config["plugins"]:
        if (
            entry.get("name") == old["name"]
            and entry.get("repository")
            and repo.repository_url(entry["repository"]) == url
        ):
            entries.append(repo.plugin_entry(new, url))
            found = True
            continue
        if new["name"] != old["name"] and entry.get("name") == new["name"]:
            raise repo.failure(
                "name_taken",
                detail="The name "
                + new["name"]
                + " is already registered in the marketplace for another plugin",
                name=new["name"],
            )
        entries.append(entry)
    if not found:
        raise repo.failure(
            "not_listed",
            detail="The marketplace does not list this plugin (name and repository)",
            path=market,
        )
    config["plugins"] = entries
    local = repo.read(market / ".local/marketplace.json", {})
    sources = local.get("sources", {})
    if (
        old["name"] in sources
        and repo.checkout_path(market, sources[old["name"]]).resolve() != root.resolve()
    ):
        raise repo.failure(
            "checkout_differs",
            detail="Existing local checkout differs; review this mapping before replacement",
            path=market / ".local/marketplace.json",
        )
    if new["name"] != old["name"]:
        sources.pop(old["name"], None)
        sources[new["name"]] = os.path.relpath(root, market)
        local["sources"] = sources
    files = {market / "marketplace.json": repo.encode(config)}
    files.update(repo.catalog_files(market, config))
    if new["name"] != old["name"]:
        files[market / ".local/marketplace.json"] = repo.encode(local)
    return files


def modify_marketplace(
    root, name, display_name, description, language, dry_run=False, *, ctx
):
    import repo

    if description is not None:
        raise repo.failure(
            "description_marketplace",
            detail="A marketplace has no description; change its name or display name",
        )
    verifier = repo.trusted_verify()
    structure_checked(lambda: verifier.marketplace(root), root)
    config = repo.read(root / "marketplace.json")
    new = dict(config)
    if name is not None:
        new["name"] = name
    if display_name is not None:
        new["displayName"] = display_name
    files = {root / "marketplace.json": repo.encode(new)}
    files.update(repo.catalog_files(root, new))
    sources = repo.read(root / ".local/marketplace.json", {}).get("sources", {})
    affected = (
        [{"name": key, "path": value} for key, value in sorted(sources.items())]
        if new["name"] != config["name"]
        else []
    )
    changed, pending = write(files, dry_run)
    words = ctx.texts.section("modify", language)
    notes = []
    if affected:
        notes.append(words["plugins_keep_name"].format(plugin=ctx.plugin))
    if pending:
        notes += [words["docs_note"].format(plugin=ctx.plugin), words["publish_note"]]
    return {
        "action": "modify",
        "kind": "marketplace",
        "dry_run": dry_run,
        "changed": changed,
        "would_change": pending,
        "published": False,
        "from": {
            "name": config["name"],
            "displayName": config.get("displayName", config["name"]),
        },
        "to": {"name": new["name"], "displayName": new.get("displayName", new["name"])},
        "catalog_entry_remains": False,
        "affected_plugins": affected,
        "follow_up": notes,
    }


def add_arguments(parser):
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="The plugin or marketplace repository, never the Manager installation",
    )
    parser.add_argument("--name", help="New technical name (lowercase kebab-case)")
    parser.add_argument("--display-name", help="New display name")
    parser.add_argument("--description", help="New description (plugin only)")
    parser.add_argument(
        "--marketplace",
        type=Path,
        help="Folder of the plugin's marketplace; its entry follows",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Write nothing; list the files that would change",
    )


def operate(args, language, out, *, ctx):
    import repo

    if args.name is None and args.display_name is None and args.description is None:
        raise repo.failure("ARGS_INVALID")  # nothing to change
    if args.dry_run:
        args.changed = "none"  # a dry run writes nothing
    out.write(
        json.dumps(
            modify(
                args.root,
                name=args.name,
                display_name=args.display_name,
                description=args.description,
                marketplace=args.marketplace,
                dry_run=args.dry_run,
                message_language=language,
                ctx=ctx,
            ),
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


def main(argv, ctx):
    import repo
    from messages import base as messages

    return messages.run(
        "modify",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: repo.saved_language(args.root),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared/scripts"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager/ensure")
    )
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager")
    )
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts/verify")
    )  # the checks, imported as a package
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

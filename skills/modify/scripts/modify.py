#!/usr/bin/env python3
"""Change what a plugin or marketplace repository states about itself (R24): name, display name, description.

The repository needs no setup: the kind comes from its files, never from the call; a configuration evidence that
`setup` wrote is kept in step. All files of one change are
written in one rollback-capable transaction. Nothing is committed, pushed, installed or published, and no
documentation or tests are rewritten. The shared generator library is imported from skills/_shared/scripts."""

import json
import os
import re
import sys
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def check_values(name, display_name, description):
    import workflows as flow

    if name is not None and not NAME.fullmatch(name):
        raise flow.failure("invalid_name")
    if display_name is not None and not display_name.strip():
        raise flow.failure("empty_display_name")
    if description is not None and not description.strip():
        raise flow.failure("empty_description")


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
    import workflows as flow

    messages = flow.state_helper().messages
    language = messages.language_for(root, message_language)
    values = dict(
        name=name,
        display_name=display_name,
        description=description,
        marketplace=marketplace,
        language=language,
        ctx=ctx,
    )
    planned = change(root, dry_run=True, **values)
    paths = planned["would_change"]
    if dry_run:
        entries = [
            (
                os.path.relpath(path, flow.safe_path(root)),
                "change" if Path(path).exists() else "create",
            )
            for path in paths
        ]
        return dict(
            planned,
            write_request=messages.write_request(entries, language, context=ctx),
            write_declined=messages.write_declined(language, context=ctx, skill="modify"),
        )
    existing = {path for path in paths if Path(path).exists()}
    done = change(root, dry_run=False, **values)
    return dict(
        done,
        result_message=flow.written(
            flow.safe_path(root), done["changed"], existing, language, ctx=ctx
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
    import workflows as flow

    check_values(name, display_name, description)
    if name is None and display_name is None and description is None:
        raise flow.failure("nothing_to_change")
    root = flow.safe_path(root)
    if root.resolve() == ctx.manager_root:
        raise flow.failure("manager_target", path=root)
    evidence, _ = flow.load_evidence(root, ctx=ctx)
    kind = evidence["kind"] if evidence else kind_from_files(root)
    if kind == "plugin":
        return modify_plugin(
            root,
            evidence,
            name,
            display_name,
            description,
            language,
            dry_run,
            marketplace=marketplace,
            ctx=ctx,
        )
    if kind == "marketplace":
        return modify_marketplace(
            root, evidence, name, display_name, description, language, dry_run, ctx=ctx
        )
    raise flow.failure(
        "unsupported_format",
        detail="Unsupported kind in the configuration evidence: " + str(kind),
        path=root / flow.evidence_path(ctx),
    )


def kind_from_files(root):
    """marketplace.json without plugin.json is a marketplace, a plugin.json is a plugin (as `docs` decides)."""
    import workflows as flow

    if (root / "plugin.json").is_file():
        return "plugin"
    if (root / "marketplace.json").is_file():
        return "marketplace"
    raise flow.failure("no_plugin_repository", path=root)


def write(files, dry_run):
    """(changed, pending): the files written now and the files whose bytes differ. A dry run writes nothing."""
    import workflows as flow

    pending = [
        str(path)
        for path, content in files.items()
        if not path.exists() or path.read_bytes() != content
    ]
    return ([], pending) if dry_run else (flow.apply(files, list(files)), pending)


def display_name_of(manifest):
    return (
        manifest.get("extensions", {})
        .get("com.openai", {})
        .get("interface", {})
        .get("displayName", manifest["name"])
    )


def available_marketplace(root, manifest, evidence, given=None, *, ctx):
    """The marketplace checkout of the plugin: the given folder, else the one the ignored local.json names. It counts only
    when it carries the name plugin.json (or else the configuration evidence) states; a given folder that does not is refused."""
    import workflows as flow
    from documentation import named_marketplace

    wanted = named_marketplace(manifest).get("name") or (
        (evidence or {}).get("marketplace") or {}
    ).get("name")
    previous = given or flow.plugin_local_association(root, ctx=ctx)
    if not previous:
        return None
    candidate = flow.checkout_path(root, previous)
    if not (candidate / "marketplace.json").is_file():
        if given:
            raise flow.failure("marketplace_missing", path=candidate)
        return None
    found = flow.market_identity(candidate)["name"]
    if wanted and found != wanted:
        if given:
            raise flow.failure("checkout_differs", path=candidate)
        return None
    return candidate if wanted or given else None


def structure_checked(check, root):
    """Runs a structure check of the repository; what it reports as a free text becomes the coded failure `structure_invalid`."""
    import workflows as flow

    try:
        check()
    except ValueError as exc:
        if hasattr(exc, "code"):
            raise
        raise flow.failure("structure_invalid", path=root) from exc


def modify_plugin(
    root,
    evidence,
    name,
    display_name,
    description,
    language,
    dry_run=False,
    *,
    marketplace=None,
    ctx,
):
    import workflows as flow

    verifier = flow.trusted_verify()
    flow.check_distribution(root)
    # only the structure: a plugin that was never set up has none of the managed standards
    structure_checked(lambda: verifier.structure.plugin(root), root)
    manifest = flow.read(root / "plugin.json")
    if evidence and manifest["name"] != evidence["artifact"]:
        raise flow.failure(
            "identity_differs",
            detail="plugin.json carries another name than the configuration evidence ("
            + evidence["artifact"]
            + ")",
            path=root / "plugin.json",
        )
    new = json.loads(json.dumps(manifest))
    if name is not None:
        new["name"] = name
    if display_name is not None:
        new.setdefault("extensions", {}).setdefault("com.openai", {}).setdefault("interface", {})[
            "displayName"
        ] = display_name
    if description is not None:
        new["description"] = description
    values_changed = new != manifest
    engine = flow.module(ctx.templates / "plugin/sync/scripts/plugin.py", "trusted_payload")
    files = {root / "plugin.json": flow.encode(new)}
    for path, data in engine.repository_files(new).items():
        files[root / path] = flow.encode(data)
    if evidence and new["name"] != manifest["name"]:
        updated = dict(evidence)
        updated["artifact"] = new["name"]
        files[root / flow.evidence_path(ctx)] = flow.encode(updated)
    market = available_marketplace(root, manifest, evidence, marketplace, ctx=ctx)
    if market is not None and "repository" not in new:
        market = None  # the catalog entry is found by name and repository
    if market is not None:
        files.update(catalog_update(root, market, manifest, new, ctx=ctx))
    changed, pending = write(files, dry_run)
    words = ctx.texts.section("modify", language)
    notes = [words["docs_note"].format(plugin=ctx.plugin), words["publish_note"]] if pending else []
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
    import workflows as flow

    verifier = flow.trusted_verify()
    structure_checked(lambda: verifier.marketplace(market), market)
    if flow.git_tracked(market, ".local"):
        raise flow.failure(
            "private_file_tracked",
            detail="Local configuration is tracked; review before writing private checkout mappings",
            path=market / ".local",
        )
    url = flow.repository_url(new["repository"])
    config = flow.read(market / "marketplace.json")
    entries, found = [], False
    for entry in config["plugins"]:
        if (
            entry.get("name") == old["name"]
            and entry.get("repository")
            and flow.repository_url(entry["repository"]) == url
        ):
            entries.append(flow.plugin_entry(new, url))
            found = True
            continue
        if new["name"] != old["name"] and entry.get("name") == new["name"]:
            raise flow.failure(
                "name_taken",
                detail="The name "
                + new["name"]
                + " is already registered in the marketplace for another plugin",
                name=new["name"],
            )
        entries.append(entry)
    if not found:
        raise flow.failure(
            "not_listed",
            detail="The marketplace does not list this plugin (name and repository)",
            path=market,
        )
    config["plugins"] = entries
    local = flow.read(market / ".local/marketplace.json", {})
    sources = local.get("sources", {})
    if (
        old["name"] in sources
        and flow.checkout_path(market, sources[old["name"]]).resolve() != root.resolve()
    ):
        raise flow.failure(
            "checkout_differs",
            detail="Existing local checkout differs; review this mapping before replacement",
            path=market / ".local/marketplace.json",
        )
    if new["name"] != old["name"]:
        sources.pop(old["name"], None)
        sources[new["name"]] = os.path.relpath(root, market)
        local["sources"] = sources
    files = {market / "marketplace.json": flow.encode(config)}
    files.update(flow.catalog_files(market, config, ctx=ctx))
    if new["name"] != old["name"]:
        files[market / ".local/marketplace.json"] = flow.encode(local)
    return files


def modify_marketplace(
    root, evidence, name, display_name, description, language, dry_run=False, *, ctx
):
    import workflows as flow

    if description is not None:
        raise flow.failure(
            "description_marketplace",
            detail="A marketplace has no description; change its name or display name",
        )
    verifier = flow.trusted_verify()
    structure_checked(lambda: verifier.marketplace(root), root)
    config = flow.read(root / "marketplace.json")
    if evidence and config["name"] != evidence["artifact"]:
        raise flow.failure(
            "identity_differs",
            detail="marketplace.json carries another name than the configuration evidence ("
            + evidence["artifact"]
            + ")",
            path=root / "marketplace.json",
        )
    new = dict(config)
    if name is not None:
        new["name"] = name
    if display_name is not None:
        new["displayName"] = display_name
    files = {root / "marketplace.json": flow.encode(new)}
    files.update(flow.catalog_files(root, new, ctx=ctx))
    if evidence and new["name"] != config["name"]:
        updated = dict(evidence)
        updated["artifact"] = new["name"]
        files[root / flow.evidence_path(ctx)] = flow.encode(updated)
    sources = flow.read(root / ".local/marketplace.json", {}).get("sources", {})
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
        "from": {"name": config["name"], "displayName": config.get("displayName", config["name"])},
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
        "--marketplace", type=Path, help="Folder of the plugin's marketplace; its entry follows"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Write nothing; list the files that would change"
    )


def operate(args, language, out, *, ctx):
    import workflows as flow

    if args.name is None and args.display_name is None and args.description is None:
        raise flow.failure("ARGS_INVALID")  # nothing to change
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
    import messages_base
    import workflows as flow

    return messages_base.run(
        "modify",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: flow.state_helper().messages.saved_language(args.root),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared/scripts"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts/verify")
    )  # the checks, imported as a package
    from runtime_context import resolve

    sys.path.insert(
        1, str(Path(__file__).resolve().parents[2] / "setup/scripts")
    )  # the entry file makes the setup package (state) importable
    sys.exit(main(sys.argv[1:], resolve(__file__)))

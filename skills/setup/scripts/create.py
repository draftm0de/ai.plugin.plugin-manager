#!/usr/bin/env python3
"""Start a new plugin or marketplace in an empty Git repository (R64) with only the files its host needs.

Nothing existing is replaced except `.gitignore`, which gets missing rules. All files of one call, those of the
marketplace of a new plugin included, are written in one rollback-capable transaction. No clone, commit or push."""

import json
import os
import sys
from pathlib import Path

SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"


def check_target(root, *, ctx):
    """(root, address) of a Git repository with a GitHub origin that holds no plugin and no marketplace yet."""
    import workflows as flow

    root = flow.safe_path(root)
    if root.resolve() == ctx.manager_root:
        raise flow.failure("manager_target", path=root)
    for name, code in (
        ("plugin.json", "product_exists"),
        ("marketplace.json", "marketplace_in_plugin_folder"),
    ):
        if (root / name).exists() or (root / name).is_symlink():
            raise flow.failure(code, path=root / name)
    return root, flow.git_repository(root)


def new_plugin(
    root,
    *,
    name,
    display_name,
    author,
    skill=None,
    skill_description=None,
    description=None,
    marketplace=None,
    message_language=None,
    ctx,
):
    """plugin.json, its Claude manifest, a first skill if one is wanted and, when a marketplace folder is given, its entry
    there."""
    import skill as skills
    import workflows as flow
    from documentation import MARKETPLACE_KEY, marketplace_entry

    root, address = check_target(root, ctx=ctx)
    flow.identity(name, display_name)
    if not (author or "").strip():
        raise flow.failure("facts_missing")
    if skill is not None:
        skills.check_name(skill)
        skill_description = skills.checked_description(skill_description)
    language = flow.state_helper().messages.language_for(root, message_language)
    description = (description or "").strip() or ctx.texts.section("generator", language)[
        "skeleton_description"
    ]
    extensions = {"com.openai": {"interface": {"displayName": display_name}}}
    market = None
    if marketplace is not None:
        market = flow.safe_path(marketplace)
        if root == market or root.is_relative_to(market) or market.is_relative_to(root):
            raise flow.failure("same_repository")
        flow.market_identity(market)
        extensions[MARKETPLACE_KEY] = marketplace_entry(market)
    manifest = {
        "$schema": SCHEMA,
        "name": name,
        "description": description,
        "author": {"name": author.strip()},
        "repository": address,
        "extensions": extensions,
    }
    files = {root / "plugin.json": flow.encode(manifest)}
    engine = flow.module(ctx.templates / "plugin/sync/scripts/plugin.py", "trusted_payload")
    for path, data in engine.repository_files(manifest).items():
        files[root / path] = flow.encode(data)
    if skill is not None:
        files[root / "skills" / skill / "SKILL.md"] = skills.skill_file(
            root, name, skill, skill_description, ctx=ctx
        )
    ignore, content = flow.ignore_file(root, new_plugin=True, ctx=ctx)
    files[ignore] = content
    replace = [ignore]
    if market is not None:
        listed = listing(root, market, manifest, address, ctx=ctx)
        files.update(listed)
        replace += list(listed)
    return written("new-plugin", root, files, replace, language, ctx=ctx)


def listing(root, market, manifest, address, *, ctx):
    """The files of the marketplace that list the new plugin and remember where it is checked out on this machine."""
    import workflows as flow

    try:
        flow.trusted_verify().structure.marketplace(market)
    except ValueError as exc:
        if hasattr(exc, "code"):
            raise
        raise flow.failure("structure_invalid", path=market) from exc
    config = flow.read(market / "marketplace.json")
    if any(entry.get("name") == manifest["name"] for entry in config["plugins"]):
        raise flow.failure("name_taken", name=manifest["name"])
    config["plugins"] = [*config["plugins"], flow.plugin_entry(manifest, address)]
    files = {market / "marketplace.json": flow.encode(config)}
    files.update(flow.catalog_files(market, config, ctx=ctx))
    if flow.git_tracked(market, ".local"):
        raise flow.failure("private_file_tracked", path=market / ".local")
    local, sources = flow.marketplace_local(market)
    local["sources"] = dict(sources, **{manifest["name"]: os.path.relpath(root, market)})
    files[market / ".local/marketplace.json"] = flow.encode(local)
    ignore, content = flow.ignore_file(market, ctx=ctx)
    files[ignore] = content
    return files


def new_marketplace(root, *, name, display_name, owner, message_language=None, ctx):
    """marketplace.json without plugins and the catalogs of both hosts."""
    import workflows as flow

    root, _ = check_target(root, ctx=ctx)
    flow.identity(name, display_name)
    if not (owner or "").strip():
        raise flow.failure("facts_missing")
    config = {
        "name": name,
        "displayName": display_name,
        "owner": {"name": owner.strip()},
        "plugins": [],
    }
    files = {root / "marketplace.json": flow.encode(config)}
    files.update(flow.catalog_files(root, config, ctx=ctx))
    ignore, content = flow.ignore_file(root, new_plugin=True, ctx=ctx)
    files[ignore] = content
    language = flow.state_helper().messages.language_for(root, message_language)
    return written("new-marketplace", root, files, [ignore], language, ctx=ctx)


def written(action, root, files, replace, language, *, ctx):
    import workflows as flow

    existing = {str(path) for path in files if path.exists()}
    changed = flow.apply(files, replace)
    return {
        "action": action,
        "changed": changed,
        "published": False,
        "result_message": flow.written(root, changed, existing, language, ctx=ctx),
    }


def add_arguments(parser):
    parser.add_argument("what", choices=("check", "plugin", "marketplace"))
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="The new repository")
    parser.add_argument("--name", help="Technical name (lowercase kebab-case)")
    parser.add_argument("--display-name", help="Display name")
    parser.add_argument("--publisher", help="Publisher of the plugin or marketplace")
    parser.add_argument("--description", help="Description of the plugin; may stay open")
    parser.add_argument("--skill", help="Technical name of a first skill; may be left for later")
    parser.add_argument("--skill-description", help="What the first skill does, in one sentence")
    parser.add_argument(
        "--marketplace", type=Path, help="Folder of the marketplace that lists the plugin"
    )


def operate(args, language, out, *, ctx):
    import workflows as flow

    if args.what == "check":
        args.changed = "none"  # the check writes nothing
        _, address = check_target(args.root, ctx=ctx)
        result = {"action": "check", "repository": address}
    else:
        needed = [args.name, args.display_name, args.publisher]
        if None in needed or (args.skill is None) != (args.skill_description is None):
            raise flow.failure("ARGS_INVALID")
        if args.what == "plugin":
            result = new_plugin(
                args.root,
                name=args.name,
                display_name=args.display_name,
                author=args.publisher,
                skill=args.skill,
                skill_description=args.skill_description,
                description=args.description,
                marketplace=args.marketplace,
                message_language=language,
                ctx=ctx,
            )
        else:
            result = new_marketplace(
                args.root,
                name=args.name,
                display_name=args.display_name,
                owner=args.publisher,
                message_language=language,
                ctx=ctx,
            )
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


def main(argv, ctx):
    import messages_base
    import workflows as flow

    return messages_base.run(
        "setup",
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
    skills_folder = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(skills_folder / "_shared/scripts"))
    sys.path.insert(0, str(skills_folder / "_shared/scripts/verify"))  # the checks as a package
    sys.path.insert(1, str(skills_folder / "setup/scripts"))  # the setup package (state)
    sys.path.insert(1, str(skills_folder / "skill/scripts"))  # renders the first skill
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

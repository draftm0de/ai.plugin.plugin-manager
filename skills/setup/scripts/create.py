"""Start a new plugin or marketplace in an empty Git repository with only the files its host needs, and add a license
to a plugin that has none.

Nothing existing is replaced except `.gitignore`, which gets missing rules. All files of one call, those of the
marketplace of a new plugin included, are written in one rollback-capable transaction. No clone, commit or push."""

import json
import os
import sys
from pathlib import Path

SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"


def check_target(root, *, ctx):
    """(root, address) of a Git repository with a GitHub origin that holds no plugin and no marketplace yet."""
    import repo

    root = repo.safe_path(root)
    if root.resolve() == ctx.plugin_root:
        raise repo.failure("manager_target", path=root)
    for name, code in (
        ("plugin.json", "product_exists"),
        ("marketplace.json", "marketplace_in_plugin_folder"),
    ):
        if (root / name).exists() or (root / name).is_symlink():
            raise repo.failure(code, path=root / name)
    return root, repo.git_repository(root)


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
    import repo
    import skill as skills
    from documentation import MARKETPLACE_KEY, marketplace_entry

    root, address = check_target(root, ctx=ctx)
    repo.identity(name, display_name)
    if not (author or "").strip():
        raise repo.failure("facts_missing")
    if skill is not None:
        skills.check_name(skill)
        skill_description = skills.checked_description(skill_description)
    language = repo.language_for(root, message_language)
    description = (description or "").strip() or ctx.texts.section(
        "generator", language
    )["skeleton_description"]
    extensions = {"com.openai": {"interface": {"displayName": display_name}}}
    market = None
    if marketplace is not None:
        market = repo.safe_path(marketplace)
        if root == market or root.is_relative_to(market) or market.is_relative_to(root):
            raise repo.failure("same_repository")
        repo.market_identity(market)
        extensions[MARKETPLACE_KEY] = marketplace_entry(market)
    manifest = {
        "$schema": SCHEMA,
        "name": name,
        "description": description,
        "author": {"name": author.strip()},
        "repository": address,
        "extensions": extensions,
    }
    files = {root / "plugin.json": repo.encode(manifest)}
    files[root / ".claude-plugin/plugin.json"] = repo.encode(
        repo.claude_manifest(manifest)
    )
    if skill is not None:
        files[root / "skills" / skill / "SKILL.md"] = skills.skill_file(
            root, name, skill, skill_description, ctx=ctx
        )
    ignore, content = repo.ignore_file(root, ctx=ctx)
    files[ignore] = content
    replace = [ignore]
    if market is not None:
        listed = listing(root, market, manifest, address, ctx=ctx)
        files.update(listed)
        replace += list(listed)
    return written("new-plugin", root, files, replace, language, ctx=ctx)


def listing(root, market, manifest, address, *, ctx):
    """The files of the marketplace that list the new plugin and remember where it is checked out on this machine."""
    import repo

    try:
        repo.trusted_verify().structure.marketplace(market)
    except ValueError as exc:
        if hasattr(exc, "code"):
            raise
        raise repo.failure("structure_invalid", path=market) from exc
    config = repo.read(market / "marketplace.json")
    if any(entry.get("name") == manifest["name"] for entry in config["plugins"]):
        raise repo.failure("name_taken", name=manifest["name"])
    config["plugins"] = [*config["plugins"], repo.plugin_entry(manifest, address)]
    files = {market / "marketplace.json": repo.encode(config)}
    files.update(repo.catalog_files(market, config))
    if repo.git_tracked(market, ".local"):
        raise repo.failure("private_file_tracked", path=market / ".local")
    local, sources = repo.marketplace_local(market)
    local["sources"] = dict(
        sources, **{manifest["name"]: os.path.relpath(root, market)}
    )
    files[market / ".local/marketplace.json"] = repo.encode(local)
    ignore, content = repo.ignore_file(market, ctx=ctx)
    files[ignore] = content
    return files


def new_marketplace(root, *, name, display_name, owner, message_language=None, ctx):
    """marketplace.json without plugins and the catalogs of both hosts."""
    import repo

    root, _ = check_target(root, ctx=ctx)
    repo.identity(name, display_name)
    if not (owner or "").strip():
        raise repo.failure("facts_missing")
    config = {
        "name": name,
        "displayName": display_name,
        "owner": {"name": owner.strip()},
        "plugins": [],
    }
    files = {root / "marketplace.json": repo.encode(config)}
    files.update(repo.catalog_files(root, config))
    ignore, content = repo.ignore_file(root, ctx=ctx)
    files[ignore] = content
    language = repo.language_for(root, message_language)
    return written("new-marketplace", root, files, [ignore], language, ctx=ctx)


def written(action, root, files, replace, language, *, ctx):
    import repo

    existing = {str(path) for path in files if path.exists()}
    changed = repo.apply(files, replace)
    return {
        "action": action,
        "changed": changed,
        "published": False,
        "result_message": repo.written(root, changed, existing, language, ctx=ctx),
    }


def add_arguments(parser):
    parser.add_argument("what", choices=("check", "plugin", "marketplace", "license"))
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="The new repository"
    )
    parser.add_argument("--name", help="Technical name (lowercase kebab-case)")
    parser.add_argument("--display-name", help="Display name")
    parser.add_argument("--publisher", help="Publisher of the plugin or marketplace")
    parser.add_argument(
        "--description", help="Description of the plugin; may stay open"
    )
    parser.add_argument(
        "--skill", help="Technical name of a first skill; may be left for later"
    )
    parser.add_argument(
        "--skill-description", help="What the first skill does, in one sentence"
    )
    parser.add_argument(
        "--marketplace",
        type=Path,
        help="Folder of the marketplace that lists the plugin",
    )
    parser.add_argument("--license", help="license only: confirmed identifier")
    parser.add_argument(
        "--license-file",
        type=Path,
        help="Confirmed complete license text; copied unchanged",
    )
    parser.add_argument(
        "--copyright-year", help="Confirmed MIT copyright year or range"
    )
    parser.add_argument("--copyright-holder", help="Confirmed MIT rights holder")


def operate(args, language, out, *, ctx):
    import repo

    if args.what == "check":
        args.changed = "none"  # the check writes nothing
        _, address = check_target(args.root, ctx=ctx)
        result = {"action": "check", "repository": address}
    elif args.what == "license":
        from licensing import license_plugin

        if args.license is None:
            raise repo.failure("ARGS_INVALID")
        result = license_plugin(
            args.root,
            args.license,
            args.license_file,
            args.copyright_year,
            args.copyright_holder,
            message_language=language,
            ctx=ctx,
        )
    else:
        needed = [args.name, args.display_name, args.publisher]
        if None in needed or (args.skill is None) != (args.skill_description is None):
            raise repo.failure("ARGS_INVALID")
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
    import repo
    from messages import base as messages

    return messages.run(
        "setup",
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
    skills_folder = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(skills_folder / "_shared/scripts"))
    sys.path.insert(0, str(skills_folder / "_plugins/plugin-manager/ensure"))
    sys.path.insert(0, str(skills_folder / "_plugins/plugin-manager"))
    sys.path.insert(
        0, str(skills_folder / "_shared/scripts/verify")
    )  # the checks as a package
    sys.path.insert(1, str(skills_folder / "skill/scripts"))  # renders the first skill
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

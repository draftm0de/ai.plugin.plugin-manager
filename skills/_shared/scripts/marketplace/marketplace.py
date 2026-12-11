"""Generate or validate the committed host catalogs of a marketplace from marketplace.json. Never publishes or installs.
Usage: python3 -B marketplace/marketplace.py check|sync --source <repository>; in a repository: make sync, make check.
Managed by the plugin manager: do not edit."""

import json
import re
import sys
from pathlib import Path

# The checks lie next to this folder, in the Plugin Manager as in the tools of a repository.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verify"))
from common import NAME, failure, read, run_command, safe

REPOSITORY = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git")
ENTRY_FIELDS = {"name", "displayName", "description", "repository"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def expected(root):
    """{relative path: content} of both host catalogs; an unsupported marketplace.json is refused."""
    config = read(root, "marketplace.json")
    file = str(root / "marketplace.json")
    if "version" in config:
        raise failure("MARKETPLACE_VERSION_PINNED", path=file)
    name = config.get("name")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise failure("MARKETPLACE_NAME_INVALID", path=file)
    display, owner = config.get("displayName"), config.get("owner")
    if not text(display) or not isinstance(owner, dict) or not owner.get("name"):
        raise failure("MARKETPLACE_DISPLAY_MISSING", path=file)
    if not isinstance(config.get("plugins"), list):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=file)
    claude = {
        "name": name,
        "owner": owner,
        "metadata": {"description": display},
        "plugins": [],
    }
    codex = {"name": name, "interface": {"displayName": display}, "plugins": []}
    seen = set()
    for entry in config["plugins"]:
        if not isinstance(entry, dict):
            raise failure("FILE_FORMAT_UNSUPPORTED", path=file)
        if "version" in entry:
            raise failure("MARKETPLACE_VERSION_PINNED", path=file)
        if "path" in entry:
            raise failure("MARKETPLACE_ENTRY_EMBEDDED", path=file)
        if set(entry) - ENTRY_FIELDS:
            raise failure("MARKETPLACE_ENTRY_FIELDS", path=file)
        repository = entry.get("repository")
        if not isinstance(repository, str) or not REPOSITORY.fullmatch(repository):
            raise failure("MARKETPLACE_ENTRY_REPOSITORY", path=file)
        plugin = entry.get("name")
        if not isinstance(plugin, str) or not NAME.fullmatch(plugin) or plugin in seen:
            raise failure("MARKETPLACE_ENTRY_NAME", path=file)
        if not text(entry.get("displayName")) or not text(entry.get("description")):
            raise failure("MARKETPLACE_ENTRY_TEXT", path=file)
        seen.add(plugin)
        source = {"source": "url", "url": repository}
        claude["plugins"].append(
            {
                "name": plugin,
                "source": source,
                "description": entry["description"],
                "displayName": entry["displayName"],
            }
        )
        codex["plugins"].append(
            {
                "name": plugin,
                "source": source,
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }
        )
    return {
        ".claude-plugin/marketplace.json": claude,
        ".agents/plugins/marketplace.json": codex,
    }


def catalogs(source, check=False):
    root = Path(source).expanduser().resolve()
    files = expected(root)
    targets = {relative: safe(root, relative) for relative in files}
    drift = [
        relative
        for relative, data in files.items()
        if not targets[relative].is_file() or read(root, relative) != data
    ]
    if check and drift:
        raise failure("CATALOG_STALE", files=", ".join(drift))
    if not check:
        for relative in drift:
            path = targets[relative]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(files[relative], ensure_ascii=False, indent=2) + "\n"
            )
    return {"valid": True, "files": list(files), "updated": [] if check else drift}


def add_arguments(parser):
    parser.add_argument("command", choices=("check", "sync"))
    parser.add_argument(
        "--source", type=Path, default=Path.cwd(), help="Marketplace root"
    )


def operate(args, language, out):
    if args.command == "sync":
        args.changed = (
            None  # it writes, so a failure does not claim that nothing was changed
        )
    result = catalogs(args.source, check=args.command == "check")
    out.write(json.dumps(result, indent=2) + "\n")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    action = next((word for word in argv if word in ("check", "sync")), "sync")
    return run_command(__file__, argv, add_arguments, operate, action=action)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())

"""Install working-tree snapshots of the plugins of a marketplace through one development marketplace. The checkouts are
read only from the ignored .local/marketplace.json; they are taken as they are, uncommitted edits included. After an edit
or a branch switch run it again and open a new host session. Nothing is committed, pushed or published.
Usage: python3 -B marketplace/local_plugins.py install-local --source <marketplace> [--target claude|codex] [--dry-run];
in a repository: make install-local. Managed by the plugin manager: do not edit."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# The checks lie next to this folder, in the Plugin Manager as in the tools of a repository.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verify"))
import marketplace as catalog
import plugin_payload
from common import failure, read, run_command, safe

MARKER = ".draftmode-local-marketplace"
LOCAL = ".local/marketplace.json"
TARGETS = ("claude", "codex")


def prepare(root, target):
    """(name, catalog path, catalog, snapshots) of the development marketplace. Writes nothing."""
    catalogs = catalog.expected(root)
    config = read(root, "marketplace.json")
    local_file = safe(root, LOCAL)
    local = read(root, LOCAL) if local_file.exists() else {}
    sources = local.get("sources", {})
    if not isinstance(sources, dict):
        raise failure("LOCAL_SOURCES_INVALID", path=str(local_file))
    snapshots = {}
    for entry in config["plugins"]:
        name = entry["name"]
        configured = sources.get(name)
        if not isinstance(configured, str) or not configured:
            raise failure("LOCAL_CHECKOUT_MISSING", name=name, path=str(local_file))
        source = Path(configured).expanduser()
        source = (source if source.is_absolute() else root / source).resolve()
        if not (source / "plugin.json").is_file():
            raise failure("LOCAL_IDENTITY_MISMATCH", name=name, path=str(source))
        version, portable, claude = plugin_payload.payload(source)
        manifest = json.loads(portable["plugin.json"])
        if manifest["name"] != name or str(manifest.get("repository", "")).removesuffix(
            ".git"
        ) != entry["repository"].removesuffix(".git"):
            raise failure("LOCAL_IDENTITY_MISMATCH", name=name, path=str(source))
        files = claude if target == "claude" else plugin_payload.codex_payload(portable)
        snapshots[name] = {"files": files, "version": version, "source": str(source)}
    marketplace = config["name"] + "-dev"
    key = (
        ".claude-plugin/marketplace.json"
        if target == "claude"
        else ".agents/plugins/marketplace.json"
    )
    listing = catalogs[key]
    listing["name"] = marketplace
    if target == "codex":
        listing["interface"]["displayName"] = config["displayName"] + " (Development)"
    for entry in listing["plugins"]:
        name = entry["name"]
        if target == "claude":
            entry["source"] = "./plugins/" + name
            entry["version"] = snapshots[name]["version"]
        else:
            entry["source"] = {"source": "local", "path": "./plugins/" + name}
    return marketplace, key, listing, snapshots


def write_snapshot(destination, marketplace, key, listing, snapshots):
    """Replace the development marketplace as a whole; only one this tool wrote is ever replaced."""
    marker = destination / MARKER
    if destination.exists() and (
        not marker.is_file()
        or marker.is_symlink()
        or marker.read_text().strip() != marketplace
    ):
        raise failure("LOCAL_OUTPUT_FOREIGN", path=str(destination))
    output = destination.parent
    output.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=".staged-", dir=output))
    backup = None
    try:
        (staged / MARKER).write_text(marketplace + "\n")
        for name, snapshot in snapshots.items():
            for relative, content in snapshot["files"].items():
                path = staged / "plugins" / name / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        path = staged / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(listing, ensure_ascii=False, indent=2) + "\n")
        if destination.exists():
            backup = Path(tempfile.mkdtemp(prefix=".backup-", dir=output))
            backup.rmdir()
            destination.rename(backup)
        try:
            staged.rename(destination)
        except OSError:
            if backup:
                backup.rename(destination)
                backup = None
            raise
    finally:
        if staged.exists():
            shutil.rmtree(staged)
        if backup and backup.exists():
            shutil.rmtree(backup)


def install_local(source, target="claude", dry_run=False):
    root = Path(source).expanduser().resolve()
    marketplace, key, listing, snapshots = prepare(root, target)
    # No part of the way to the output may be a link. Host caches are managed by the CLI.
    destination = safe(root, "dist/local-development/" + target + "-marketplace")
    write_snapshot(destination, marketplace, key, listing, snapshots)
    commands = [[target, "plugin", "marketplace", "add", str(destination)]]
    for name in snapshots:
        selector = name + "@" + marketplace
        commands.append(
            ["codex", "plugin", "add", selector, "--json"]
            if target == "codex"
            else ["claude", "plugin", "install", selector, "--scope", "user"]
        )
    if not dry_run:
        if not shutil.which(target):
            raise failure("HOST_CLI_MISSING", cli=target, path=str(destination))
        for command in commands:
            try:
                subprocess.run(command, check=True)
            except subprocess.CalledProcessError as exc:
                raise failure("HOST_COMMAND_FAILED", command=" ".join(command)) from exc
    return {
        "marketplace": marketplace,
        "path": str(destination),
        "plugins": {
            name: {key: value for key, value in data.items() if key != "files"}
            for name, data in snapshots.items()
        },
        "commands": commands,
        "executed": not dry_run,
        "published": False,
        "next": "Open a new local session. Enable only the intended remote or development copy.",
    }


def add_arguments(parser):
    parser.add_argument("command", choices=("install-local",))
    parser.add_argument(
        "--source", type=Path, default=Path.cwd(), help="Marketplace root"
    )
    parser.add_argument("--target", choices=TARGETS, default="claude")
    parser.add_argument(
        "--dry-run", action="store_true", help="Build the snapshots, install none"
    )


def operate(args, language, out):
    args.changed = (
        None  # it writes, so a failure does not claim that nothing was changed
    )
    result = install_local(args.source, args.target, args.dry_run)
    out.write(json.dumps(result, indent=2) + "\n")


def main(argv=None):
    return run_command(__file__, argv, add_arguments, operate, action="install-local")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())

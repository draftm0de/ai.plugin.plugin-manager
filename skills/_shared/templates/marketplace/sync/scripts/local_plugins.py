#!/usr/bin/env python3
"""Install working-tree snapshots through one shared development marketplace."""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/_shared/scripts"))
import messages_base

ROOT = Path(__file__).resolve().parents[1]


class Failure(messages_base.Failure, ValueError):
    """A failure with a message code; still a ValueError for callers that catch one."""


class Texts(messages_base.Texts):
    """A marketplace has no texts of its own: its sentences about what was already changed stand in the managed base texts."""

    def section(self, name, language):
        if name != "changed":
            return super().section(name, language)
        return self._read("base/" + messages_base.pick_language(language) + ".json")["changed"]


MARKER = ".draftmode-local-marketplace"


def strict_json(text, path):
    """Reject ambiguous or non-round-trippable JSON before planning writes."""

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise Failure("FILE_AMBIGUOUS", path=str(path))
            result[key] = value
        return result

    def invalid_constant(value):
        raise Failure("FILE_AMBIGUOUS", path=str(path))

    def finite_number(value):
        import math
        from decimal import Decimal

        number = float(value)
        if not math.isfinite(number):
            raise Failure("FILE_AMBIGUOUS", path=str(path))
        if Decimal(value) != Decimal(str(number)):
            raise Failure("FILE_AMBIGUOUS", path=str(path))
        return number

    return json.loads(
        text, object_pairs_hook=unique, parse_constant=invalid_constant, parse_float=finite_number
    )


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def prepare(root, target):
    root = Path(root).resolve()
    catalogs = module(root / "scripts/marketplace.py", "shared_catalog").expected(root)
    config = strict_json((root / "marketplace.json").read_text(), str(root / "marketplace.json"))
    local_file = root / ".local/marketplace.json"
    local = strict_json(local_file.read_text(), str(local_file)) if local_file.exists() else {}
    sources = local.get("sources", {})
    if not isinstance(sources, dict):
        raise Failure("LOCAL_SOURCES_INVALID", path=str(local_file))
    engine = module(Path(__file__).with_name("plugin_payload.py"), "snapshot_payload")
    snapshots = {}
    for entry, catalog_entry in zip(
        config["plugins"], catalogs[".claude-plugin/marketplace.json"]["plugins"]
    ):
        name = catalog_entry["name"]
        configured = sources.get(name)
        if not isinstance(configured, str) or not configured:
            raise Failure("LOCAL_CHECKOUT_MISSING", name=name, path=str(local_file))
        source = Path(configured).expanduser()
        if not source.is_absolute():
            source = root / source
        source = source.resolve()
        engine.ROOT = source
        manifest = engine.configuration()[0]
        if manifest["name"] != name:
            raise Failure("LOCAL_IDENTITY_MISMATCH", name=name, path=str(source))
        if "repository" in entry and manifest.get("repository", "").removesuffix(".git") != entry[
            "repository"
        ].removesuffix(".git"):
            raise Failure("LOCAL_REPOSITORY_MISMATCH", name=name, path=str(source))
        version, portable, claude = engine.payload()
        files = claude if target == "claude" else engine.codex_payload(portable)
        snapshots[name] = {"files": files, "version": version, "source": str(source)}
    marketplace = config["name"] + "-dev"
    catalog_key = (
        ".claude-plugin/marketplace.json"
        if target == "claude"
        else ".agents/plugins/marketplace.json"
    )
    catalog = catalogs[catalog_key]
    catalog["name"] = marketplace
    if target == "codex":
        catalog["interface"]["displayName"] = config["displayName"] + " (Development)"
    for entry in catalog["plugins"]:
        name = entry["name"]
        entry["source"] = (
            "./plugins/" + name
            if target == "claude"
            else {"source": "local", "path": "./plugins/" + name}
        )
        if target == "claude":
            entry["version"] = snapshots[name]["version"]
    return marketplace, catalog_key, catalog, snapshots


def install_local(target, dry_run=False, root=ROOT):
    if target not in ("claude", "codex"):
        raise Failure("ARGS_INVALID")
    root = Path(root).resolve()
    marketplace, catalog_key, catalog, snapshots = prepare(root, target)
    output = root / "dist/local-development"
    destination = output / (target + "-marketplace")
    # Reject foreign outputs before any replacement. Host caches are managed by the CLI.
    if any(path.is_symlink() for path in (destination, *destination.parents)):
        raise Failure("LOCAL_OUTPUT_LINK", path=str(destination))
    marker = destination / MARKER
    if destination.exists() and (
        not marker.is_file() or marker.is_symlink() or marker.read_text().strip() != marketplace
    ):
        raise Failure("LOCAL_OUTPUT_FOREIGN", path=str(destination))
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
        path = staged / catalog_key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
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
            raise Failure("LOCAL_CLI_MISSING", target=target, changed="local_copies")
        for number, command in enumerate(commands):
            try:
                subprocess.run(command, check=True)
            except subprocess.CalledProcessError as exc:
                raise Failure(
                    "LOCAL_HOST_COMMAND_FAILED",
                    command=" ".join(command),
                    changed="local_host_partly" if number else "local_host_unsure",
                ) from exc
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


def main(argv, out, err):
    """The command frame prints a failure as its finished message; this tool is no skill, so the message names no call."""

    def configure(parser):
        parser.add_argument("action", choices=["install-local"])
        parser.add_argument("--target", choices=["claude", "codex"], default="claude")
        parser.add_argument("--dry-run", action="store_true")

    def body(args, language, out):
        out.write(json.dumps(install_local(args.target, args.dry_run), indent=2) + "\n")

    return messages_base.run(
        "install-local",
        argv,
        None,
        out,
        err,
        configure,
        body,
        Texts(ROOT / "skills/_shared/messages"),
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))

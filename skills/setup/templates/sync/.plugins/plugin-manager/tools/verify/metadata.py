"""Generate or validate the committed host metadata of a plugin. Never publishes or installs.
Usage: python3 -B verify/metadata.py check|sync --source <repository>; in a repository: make sync, make check.
Managed by the plugin manager: do not edit."""

import json
import sys
from pathlib import Path

from common import NAME, failure, run_command, safe, strict_json

CONFIG_KEY = "io.draftmode.distribution"


def read_file(path):
    if path.is_symlink() or not path.is_file():
        raise failure("SOURCE_NOT_REGULAR", path=str(path))
    return path.read_bytes()


def distribution(manifest, root):
    """The distribution configuration. Another `*.distribution` key is an unsupported format, never ignored."""
    extensions = manifest.get("extensions", {})
    other = sorted(
        key for key in extensions if key.endswith(".distribution") and key != CONFIG_KEY
    )
    if other:
        raise failure(
            "DISTRIBUTION_KEY_UNSUPPORTED",
            path=str(root / "plugin.json"),
            key=", ".join(other),
        )
    return extensions.get(CONFIG_KEY, {})


def configuration(root):
    manifest = strict_json(read_file(root / "plugin.json"), root / "plugin.json")
    if not isinstance(manifest, dict):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    name = manifest.get("name")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise failure("PLUGIN_NAME_INVALID", path=str(root / "plugin.json"))
    if "version" in manifest:
        raise failure("PLUGIN_VERSION_PINNED", path=str(root / "plugin.json"))
    if (
        not isinstance(manifest.get("description"), str)
        or not manifest["description"].strip()
    ):
        raise failure("PLUGIN_DESCRIPTION_MISSING", path=str(root / "plugin.json"))
    if not isinstance(manifest.get("extensions", {}), dict):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    config = distribution(manifest, root)
    if not isinstance(config, dict) or set(config) - {"skillRoot", "files", "catalogs"}:
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    if not isinstance(config.get("catalogs", True), bool):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    skill_root = config.get("skillRoot", "skills")
    if skill_root != "skills":
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    if config.get("catalogs", False):
        raise failure("PLUGIN_OWNS_CATALOG", path=str(root / "plugin.json"))
    for obsolete in (
        ".claude/skills",
        ".agents/skills",
        "marketplace.json",
        ".claude-plugin/marketplace.json",
        ".agents/plugins/marketplace.json",
        ".codex-plugin/marketplace.json",
    ):
        if (root / obsolete).exists() or (root / obsolete).is_symlink():
            raise failure("PLUGIN_LAYOUT_OBSOLETE", path=str(root / obsolete))
    if "marketplace" in config:
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    extra = config.get("files", {})
    if not isinstance(extra, dict):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    for destination, origin in extra.items():
        if (
            not isinstance(destination, str)
            or not destination
            or Path(destination).is_absolute()
            or any(
                part in (".", "..") or part.startswith(".")
                for part in destination.split("/")
            )
            or destination == "plugin.json"
        ):
            raise failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=str(destination))
        if isinstance(origin, str) and (
            any(part.startswith(".env") for part in Path(origin).parts)
            or Path(origin).suffix in (".pem", ".key")
        ):
            raise failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=str(origin))
        for mapped in (destination, origin):
            if isinstance(mapped, str) and (
                set(Path(mapped).parts)
                & {
                    ".git",
                    ".local",
                    ".tmp",
                    "dist",
                    ".idea",
                    ".venv",
                    "node_modules",
                    "__pycache__",
                    ".DS_Store",
                }
                or Path(mapped).suffix in (".pyc", ".pyo", ".pyd")
            ):
                raise failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=mapped)
        if not safe(root, origin).is_file():
            raise failure("DISTRIBUTION_SOURCE_MISSING", path=str(origin))
    return manifest


def repository_files(manifest):
    """Derive committed host metadata from the portable identity; no version pins."""
    claude = {
        key: manifest[key]
        for key in (
            "name",
            "description",
            "author",
            "homepage",
            "repository",
            "license",
            "keywords",
        )
        if key in manifest
    }
    display_name = (
        manifest.get("extensions", {})
        .get("com.openai", {})
        .get("interface", {})
        .get("displayName")
    )
    if display_name:
        claude["displayName"] = display_name
    return {".claude-plugin/plugin.json": claude}


def repository_metadata(source, check=False):
    root = Path(source).expanduser().resolve()
    expected = repository_files(configuration(root))
    targets = {relative: safe(root, relative) for relative in expected}
    drift = []
    for relative, data in expected.items():
        path = targets[relative]
        if not path.is_file() or strict_json(read_file(path), path) != data:
            drift.append(relative)
    if check and drift:
        raise failure("METADATA_STALE", files=", ".join(drift))
    if not check:
        for relative in drift:
            path = targets[relative]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(expected[relative], ensure_ascii=False, indent=2) + "\n"
            )
    return {"valid": True, "files": list(expected), "updated": [] if check else drift}


def add_arguments(parser):
    parser.add_argument("command", choices=("check", "sync"))
    parser.add_argument(
        "--source", type=Path, default=Path.cwd(), help="Plugin repository root"
    )


def operate(args, language, out):
    if args.command == "sync":
        args.changed = (
            None  # it writes, so a failure does not claim that nothing was changed
        )
    result = repository_metadata(args.source, check=args.command == "check")
    out.write(json.dumps(result, indent=2) + "\n")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    action = next((word for word in argv if word in ("check", "sync")), "sync")
    return run_command(__file__, argv, add_arguments, operate, action=action)


if __name__ == "__main__":
    sys.exit(main())

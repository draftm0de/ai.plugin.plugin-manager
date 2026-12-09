#!/usr/bin/env python3
"""Package a plugin checkout in memory for the local development marketplace. Writes and installs nothing."""

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/_shared/scripts"))
import messages_base

ROOT = Path(__file__).resolve().parents[1]


class Failure(messages_base.Failure, ValueError):
    """A failure with a message code; still a ValueError for callers that catch one."""


CONFIG_KEY = "io.draftmode.distribution"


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


def read_file(path):
    if path.is_symlink() or not path.is_file():
        raise Failure("SOURCE_NOT_REGULAR", path=str(path))
    return path.read_bytes()


def source_path(root, relative):
    if (
        not isinstance(relative, str)
        or not relative
        or Path(relative).is_absolute()
        or ".." in Path(relative).parts
    ):
        raise Failure("SOURCE_PATH_UNSAFE", path=str(relative))
    path = root
    for part in Path(relative).parts:
        path /= part
        if path.is_symlink():
            raise Failure("SOURCE_PATH_UNSAFE", path=str(relative))
    return path


def distribution(manifest, root):
    """The distribution configuration. Another `*.distribution` key is an unsupported format, never ignored."""
    extensions = manifest.get("extensions", {})
    other = sorted(key for key in extensions if key.endswith(".distribution") and key != CONFIG_KEY)
    if other:
        raise Failure(
            "DISTRIBUTION_KEY_UNSUPPORTED", path=str(root / "plugin.json"), key=", ".join(other)
        )
    return extensions.get(CONFIG_KEY, {})


def configuration(root=None):
    root = Path(root) if root is not None else ROOT
    manifest = strict_json(read_file(root / "plugin.json"), root / "plugin.json")
    if not isinstance(manifest, dict):
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    name = manifest.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise Failure("PLUGIN_NAME_INVALID", path=str(root / "plugin.json"))
    if "version" in manifest:
        raise Failure("PLUGIN_VERSION_PINNED", path=str(root / "plugin.json"))
    if not isinstance(manifest.get("description"), str) or not manifest["description"].strip():
        raise Failure("PLUGIN_DESCRIPTION_MISSING", path=str(root / "plugin.json"))
    if not isinstance(manifest.get("extensions", {}), dict):
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    config = distribution(manifest, root)
    if not isinstance(config, dict) or set(config) - {"skillRoot", "files", "catalogs"}:
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    if not isinstance(config.get("catalogs", True), bool):
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    skill_root = config.get("skillRoot", "skills")
    if skill_root != "skills":
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    if config.get("catalogs", False):
        raise Failure("PLUGIN_OWNS_CATALOG", path=str(root / "plugin.json"))
    for obsolete in (
        ".claude/skills",
        ".agents/skills",
        "marketplace.json",
        ".claude-plugin/marketplace.json",
        ".agents/plugins/marketplace.json",
        ".codex-plugin/marketplace.json",
    ):
        if (root / obsolete).exists() or (root / obsolete).is_symlink():
            raise Failure("PLUGIN_LAYOUT_OBSOLETE", path=str(root / obsolete))
    source = source_path(root, skill_root)
    if not source.is_dir() or not list(source.glob("*/SKILL.md")):
        raise Failure("PLUGIN_SKILLS_MISSING", path=str(source))
    market = name
    if "marketplace" in config:
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    if not isinstance(market, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", market):
        raise Failure("PLUGIN_NAME_INVALID", path=str(root / "plugin.json"))
    extra = config.get("files", {})
    if not isinstance(extra, dict):
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=str(root / "plugin.json"))
    for destination, origin in extra.items():
        if (
            not isinstance(destination, str)
            or not destination
            or Path(destination).is_absolute()
            or any(part in (".", "..") or part.startswith(".") for part in destination.split("/"))
            or destination == "plugin.json"
        ):
            raise Failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=str(destination))
        if isinstance(origin, str) and (
            any(part.startswith(".env") for part in Path(origin).parts)
            or Path(origin).suffix in (".pem", ".key")
        ):
            raise Failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=str(origin))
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
                raise Failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=mapped)
        if not source_path(root, origin).is_file():
            raise Failure("DISTRIBUTION_SOURCE_MISSING", path=str(origin))
    return manifest, source, market, extra


# Dot-named files that skeleton templates legitimately need. Exact names, files only,
# and only below a `templates` folder of a skill, plus the workflow folder of a template;
# every other dot path stays excluded.
TEMPLATE_DOT_FILES = frozenset({".gitignore.tpl", ".gitkeep"})


def allowed_resource(destination, relative, part):
    parts = relative.parts
    if destination != "skills" or "templates" not in parts[:-1]:
        return False
    dotted = [index for index, name in enumerate(parts) if name.startswith(".")]
    if len(dotted) != 1:
        return False
    index = dotted[0]
    if (
        part == ".github"
    ):  # the CI workflow a template delivers: only <kind>/sync/.github/workflows/<file>
        return (
            parts.index("templates") < index
            and parts[index - 1] == "sync"
            and parts[index + 1 : -1] == ("workflows",)
        )
    return part in TEMPLATE_DOT_FILES and part == parts[-1]


def payload():
    manifest, skill_root, market, extra = configuration()
    # Host metadata is derived from the portable manifest; no duplicate version source.
    claude = {
        key: manifest[key]
        for key in (
            "name",
            "version",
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
        manifest.get("extensions", {}).get("com.openai", {}).get("interface", {}).get("displayName")
    )
    if display_name:
        claude["displayName"] = display_name
    files = {}

    def collect(folder, destination):
        if not folder.exists():
            return
        if folder.is_symlink():
            raise Failure("PAYLOAD_LINK", path=str(folder))
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(folder)
            if path.is_symlink():
                raise Failure("PAYLOAD_LINK", path=str(relative))
            if any(part.startswith(".env") for part in relative.parts) or path.suffix in (
                ".key",
                ".pem",
            ):
                raise Failure("PAYLOAD_PRIVATE_FILE", path=str(relative))
            if any(
                (part.startswith(".") and not allowed_resource(destination, relative, part))
                or part in ("__pycache__", "node_modules", "dist")
                for part in relative.parts
            ) or path.suffix in (".pyc", ".pyo", ".pyd"):
                continue
            if path.is_file():
                files[str(Path(destination) / relative)] = read_file(path)

    collect(skill_root, "skills")
    collect(ROOT / "assets", "assets")
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        if (ROOT / name).exists():
            files[name] = read_file(ROOT / name)
    for destination, origin in extra.items():
        data = read_file(source_path(ROOT, origin))
        if destination in files and files[destination] != data:
            raise Failure("DISTRIBUTION_DESTINATION_CONFLICT", path=destination)
        files[destination] = data
    # Default package description is derived, not another manually maintained README.
    files.setdefault(
        "README.md",
        (
            "# "
            + manifest["name"]
            + "\n\n"
            + manifest["description"]
            + "\n\nThis plugin bundles its canonical skills. Activate it in your host and ask for its capabilities. "
            "Its source instructions define usage and limitations. Local packaging does not publish or install the plugin. "
            "Review host permissions and test behavior before deploying to production.\n"
        ).encode(),
    )
    commands = {}
    if (ROOT / "commands").is_symlink():
        raise Failure("PAYLOAD_LINK", path=str(ROOT / "commands"))
    for path in sorted((ROOT / "commands").glob("*.md")):
        commands["commands/" + path.name] = read_file(path)
    onboarding = manifest.get("extensions", {}).get("com.openai", {}).get("onboardingSkill")
    if onboarding and onboarding.removeprefix("./") not in files:
        raise Failure("PAYLOAD_ASSET_MISSING", name=onboarding, path=str(ROOT / "plugin.json"))
    interface = manifest.get("extensions", {}).get("com.openai", {}).get("interface", {})
    for field in ("logo", "composerIcon"):
        value = interface.get(field)
        if value and value.removeprefix("./") not in files:
            raise Failure("PAYLOAD_ASSET_MISSING", name=value, path=str(ROOT / "plugin.json"))
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode())
    for name, content in sorted({**files, **commands}.items()):
        fingerprint.update(name.encode() + b"\0" + content + b"\0")
    # Local snapshots use a content-derived cache identifier.
    # Direct repository imports use the unversioned manifests checked into Git.
    version = "0.0.0-dev.h" + fingerprint.hexdigest()[:12]
    manifest["version"] = claude["version"] = version
    # Local build configuration is not a runtime host extension.
    if "extensions" in manifest:
        manifest["extensions"].pop(CONFIG_KEY, None)

    def encode(data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()

    return (
        version,
        dict(files, **{"plugin.json": encode(manifest)}),
        dict(files, **commands, **{".claude-plugin/plugin.json": encode(claude)}),
    )


def codex_payload(portable):
    manifest = strict_json(portable["plugin.json"], ROOT / "plugin.json")
    codex = {
        key: manifest[key]
        for key in (
            "name",
            "version",
            "description",
            "author",
            "homepage",
            "repository",
            "license",
            "keywords",
        )
        if key in manifest
    }
    codex["skills"] = "./skills/"
    interface = manifest.get("extensions", {}).get("com.openai", {}).get("interface")
    if interface:
        codex["interface"] = interface
    files = {name: content for name, content in portable.items() if name != "plugin.json"}
    files[".codex-plugin/plugin.json"] = (
        json.dumps(codex, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    return files

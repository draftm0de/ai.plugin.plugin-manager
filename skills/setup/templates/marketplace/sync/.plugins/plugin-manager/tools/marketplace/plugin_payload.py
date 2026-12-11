"""Package a plugin checkout in memory for the local development marketplace. Writes and installs nothing.
Managed by the plugin manager: do not edit."""

import hashlib
import json
from pathlib import Path

# The caller put the folder of the checks on the import path.
from common import failure, strict_json
from metadata import CONFIG_KEY, configuration, read_file, repository_files

# Dot-named files that skeleton templates legitimately need. Exact names, files only,
# and only below a `templates` folder of a skill, plus the workflow folder of a template
# and the `.plugins` folder a template delivers; every other dot path stays excluded.
TEMPLATE_DOT_FILES = frozenset({".gitignore.tpl", ".gitkeep"})
TEMPLATE_KINDS = ("seed", "sync", "section")
TEMPLATE_VARIANTS = (
    "marketplace",
)  # templates/<variant>/<kind>: what ensure --variant reads


def delivered_plugins_folder(parts):
    """Whether `parts` lie below <skill>/templates[/<variant>]/<kind>/.plugins/, with no further dot path inside."""
    if parts[1:2] != ("templates",):
        return False
    start = 3 if parts[2:3] and parts[2] in TEMPLATE_VARIANTS else 2
    below = parts[start + 2 :]
    return (
        parts[start : start + 1] in tuple((kind,) for kind in TEMPLATE_KINDS)
        and parts[start + 1 : start + 2] == (".plugins",)
        and bool(below)
        and not any(name.startswith(".") for name in below)
    )


def allowed_resource(destination, relative, part):
    parts = relative.parts
    if destination != "skills" or "templates" not in parts[:-1]:
        return False
    if part == ".plugins":
        return delivered_plugins_folder(parts)
    dotted = [index for index, name in enumerate(parts) if name.startswith(".")]
    if len(dotted) != 1:
        return False
    index = dotted[0]
    if (
        part == ".github"
    ):  # the CI workflow a template delivers: <kind>/sync/.github/workflows/<file>
        return (
            parts.index("templates") < index
            and parts[index - 1] == "sync"
            and parts[index + 1 : -1] == ("workflows",)
        )
    return part in TEMPLATE_DOT_FILES and part == parts[-1]


def collect(files, folder, destination):
    """Add every distributable file below `folder`; links and private files are refused, not skipped."""
    if folder.is_symlink():
        raise failure("SOURCE_PATH_UNSAFE", path=str(folder))
    if not folder.exists():
        return
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if path.is_symlink():
            raise failure("SOURCE_PATH_UNSAFE", path=str(path))
        if any(part.startswith(".env") for part in relative.parts) or path.suffix in (
            ".key",
            ".pem",
        ):
            raise failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=str(path))
        if any(
            (part.startswith(".") and not allowed_resource(destination, relative, part))
            or part in ("__pycache__", "node_modules", "dist")
            for part in relative.parts
        ) or path.suffix in (".pyc", ".pyo", ".pyd"):
            continue
        if path.is_file():
            files[(Path(destination) / relative).as_posix()] = read_file(path)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def payload(root):
    """(version, files of the portable package, files of the Claude package) of the checkout at `root`."""
    manifest = configuration(root)
    if (root / "skills").is_symlink() or not list((root / "skills").glob("*/SKILL.md")):
        raise failure("PAYLOAD_SKILLS_MISSING", path=str(root / "skills"))
    # Host metadata is derived from the portable manifest; no duplicate version source.
    claude = repository_files(manifest)[".claude-plugin/plugin.json"]
    files = {}
    collect(files, root / "skills", "skills")
    collect(files, root / "assets", "assets")
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        if (root / name).exists():
            files[name] = read_file(root / name)
    config = manifest.get("extensions", {}).get(CONFIG_KEY, {})
    for destination, origin in config.get("files", {}).items():
        data = read_file(root / origin)
        if destination in files and files[destination] != data:
            raise failure("DISTRIBUTION_ENTRY_FORBIDDEN", path=destination)
        files[destination] = data
    # Default package description is derived, not another manually maintained README.
    files.setdefault(
        "README.md",
        (
            "# " + manifest["name"] + "\n\n" + manifest["description"] + "\n\n"
            "This plugin bundles its canonical skills. Activate it in your host and ask for its capabilities. "
            "Its source instructions define usage and limitations. Local packaging does not publish or install "
            "the plugin. Review host permissions and test behavior before deploying to production.\n"
        ).encode(),
    )
    commands = {}
    if (root / "commands").is_symlink():
        raise failure("SOURCE_PATH_UNSAFE", path=str(root / "commands"))
    for path in sorted((root / "commands").glob("*.md")):
        commands["commands/" + path.name] = read_file(path)
    host = manifest.get("extensions", {}).get("com.openai", {})
    interface = host.get("interface", {})
    for value in (
        host.get("onboardingSkill"),
        interface.get("logo"),
        interface.get("composerIcon"),
    ):
        if value and value.removeprefix("./") not in files:
            raise failure(
                "PAYLOAD_ASSET_MISSING", name=value, path=str(root / "plugin.json")
            )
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
    return (
        version,
        dict(files, **{"plugin.json": encode(manifest)}),
        dict(files, **commands, **{".claude-plugin/plugin.json": encode(claude)}),
    )


def codex_payload(portable):
    manifest = strict_json(portable["plugin.json"], "plugin.json")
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
    files = {
        name: content for name, content in portable.items() if name != "plugin.json"
    }
    files[".codex-plugin/plugin.json"] = encode(codex)
    return files

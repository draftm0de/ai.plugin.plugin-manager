"""What the skills share to read and write a person's repository: checked paths, Git facts, a write that is all or
nothing, and the finished lists a person reads. Nothing here commits, pushes or publishes."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from messages import base as messages


def failure(code, **facts):
    """A failure with a catalogue code (runtime_context.py); still a ValueError."""
    from runtime_context import Failure

    return Failure(code, **facts)


def strict_json(text):
    """Reject ambiguous or non-round-trippable JSON before planning writes."""

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field: " + key)  # caught here
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError("Invalid JSON numeric constant: " + value)  # caught here

    def finite_number(value):
        import math
        from decimal import Decimal

        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Invalid JSON numeric constant: " + value)  # caught here
        if Decimal(value) != Decimal(str(number)):
            raise ValueError(
                "Unsupported JSON numeric precision: " + value
            )  # caught here
        return number

    return json.loads(
        text,
        object_pairs_hook=unique,
        parse_constant=invalid_constant,
        parse_float=finite_number,
    )


def trusted_verify():
    """The verify package of this plugin's shared scripts, which the entry file put on the path (never a target's copy)."""
    import verify

    return verify


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def safe_path(path):
    path = Path(os.path.abspath(Path(path).expanduser()))
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise failure(
            "link_in_path",
            detail="Symlink target requires explicit review: " + str(path),
            path=path,
        )
    return path


def read(path, default=None):
    path = safe_path(path)
    if not path.exists() and default is not None:
        return default
    try:
        value = strict_json(path.read_text())
    except ValueError as exc:
        raise failure("unsupported_format", path=path, detail=str(exc)) from exc
    if not isinstance(value, dict):
        raise failure(
            "unsupported_format", path=path, detail="Expected JSON object: " + str(path)
        )
    return value


def repository_url(value):
    if not isinstance(value, str) or not value.strip():
        raise failure(
            "address_not_plain",
            detail="A GitHub address is needed, for example https://github.com/<owner>/<name>.git",
            address=value,
        )
    value = value.strip().removesuffix(".git")
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
        value,
    )
    if not match:
        raise failure("address_not_plain", address=value)
    return "https://github.com/" + match[1]


def git(root, *args):
    """Run Git in `root`; returns its output, or None when Git exits with an error. A missing Git is a plain message."""
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except FileNotFoundError:
        raise failure("git_missing") from None
    except subprocess.CalledProcessError:
        return None


def git_root(root):
    """The folder must itself be the root of a Git repository (a marketplace needs no origin)."""
    actual = git(root, "rev-parse", "--show-toplevel")
    if actual is None:
        raise failure("not_a_repository", path=root)
    if Path(actual).resolve() != root.resolve():
        raise failure("inside_repository", path=root, root=actual)


def git_tracked(root, path):
    """Whether Git tracks anything at `path` in the repository at `root`."""
    listing = git(root, "ls-files", "--", path)
    if listing is None:
        raise failure("not_a_repository", path=root)
    return bool(listing)


def suggested_repository(root):
    """The folder name as the suggested repository name in a command, or a placeholder when GitHub would not take it."""
    name = Path(root).resolve().name
    return name if re.fullmatch(r"[A-Za-z0-9_.-]+", name) else "<name>"


def git_repository(root, supplied=None):
    git_root(root)
    configured = git(root, "config", "--get", "remote.origin.url")
    if not configured:
        raise failure("no_origin", path=root, repo=suggested_repository(root))
    origin = repository_url(configured)
    if supplied and repository_url(supplied) != origin:
        raise failure("address_differs", address=supplied, origin=origin)
    return origin


def identity(name, display):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise failure(
            "invalid_name", detail="Technical name is required in lowercase kebab-case"
        )
    if not isinstance(display, str) or not display.strip():
        raise failure(
            "empty_display_name",
            detail="Display name is required separately from technical name",
        )


def file_mode(path, existed):
    """The mode a written file gets: an existing file keeps its own, a new one the usual mode of this machine."""
    if existed:
        return path.stat().st_mode & 0o777
    return 0o666 & ~usual_umask()


def usual_umask():
    """The permission mask of this machine."""
    mask = os.umask(0)
    os.umask(mask)
    return mask


def write_request(entries, language=None, *, context):
    """The question naming every file that is about to be written; `entries` are (path, create|change|delete)."""
    if not entries:
        return None
    words = context.texts.section("write", messages.pick_language(language))
    lines = [f"* {path} ({words[action]})" for path, action in sorted(entries)]
    return "\n\n".join((words["ask"], "\n".join(lines), words["may"]))


def write_declined(language=None, *, context, skill="setup"):
    words = context.texts.section("write", messages.pick_language(language))
    return words["declined"].format(plugin=context.plugin, skill=skill)


def write_result(updated=(), created=(), removed=(), language=None, *, context):
    """The files that were written, one list per kind of change; None when nothing was written."""
    words = context.texts.section("write", messages.pick_language(language))
    blocks = [
        words[key] + "\n" + "\n".join("- " + path for path in sorted(paths))
        for key, paths in (
            ("updated", updated),
            ("created", created),
            ("removed", removed),
        )
        if paths
    ]
    return "\n\n".join(blocks) or None


def saved_language(root):
    """The catalogue language of the operator language saved in the folder, else None."""
    saved = messages.saved_language_in(root)
    return messages.pick_language(saved) if saved else None


def language_for(root, requested=None):
    """The requested language, else the operator language saved in the folder, else English (never guessed)."""
    return messages.pick_language(requested or saved_language(root))


def written(root, changed, previous, message_language, *, ctx):
    """The finished list of what was written, with paths relative to the folder of the call (R50)."""
    relative = {path: os.path.relpath(path, root) for path in changed}
    return write_result(
        updated=[relative[p] for p in changed if p in previous],
        created=[relative[p] for p in changed if p not in previous],
        language=message_language,
        context=ctx,
    )


def apply(files, replace=(), plan=False):
    """Preflight the whole change, preserve foreign files, roll back on write failure. With plan nothing is written."""
    previous = {}
    changes = {}
    for path, content in files.items():
        path = safe_path(path)
        if path.exists() and not path.is_file():
            raise failure(
                "wrong_type", detail="Not a regular file: " + str(path), path=path
            )
        before = path.read_bytes() if path.exists() else None
        if before == content:
            continue
        if before is not None and path not in replace:
            raise failure("existing_differs", path=path)
        previous[path] = before
        changes[path] = content
    if plan:
        return [str(p) for p in changes]
    written, created = [], []
    try:
        for path, content in changes.items():
            missing = []
            for parent in path.parents:
                if parent.exists():
                    break
                missing.append(parent)
            path.parent.mkdir(parents=True, exist_ok=True)
            created.extend(reversed(missing))
            temp = None
            try:  # from here on the temporary file goes again, also when writing it fails
                with tempfile.NamedTemporaryFile(
                    dir=path.parent, delete=False
                ) as handle:
                    temp = Path(handle.name)
                    handle.write(content)
                os.chmod(
                    temp, file_mode(path, previous[path] is not None)
                )  # a temporary file is private; the result is not
                os.replace(temp, path)
            finally:
                if temp:
                    temp.unlink(missing_ok=True)
            written.append(path)
    except OSError:
        for path in reversed(written):
            if previous[path] is None:
                path.unlink()
            else:
                path.write_bytes(previous[path])
        for folder in reversed(
            created
        ):  # a folder this call created goes again, an inner one first, when it is empty
            try:
                folder.rmdir()
            except OSError:
                pass
        raise
    return [str(p) for p in changes]


def ignore_file(root, *, ctx):
    """(path, bytes) of `.gitignore` with the missing rules of the template added; what is there stays."""
    path = safe_path(root / ".gitignore")
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    present = [line.rstrip("\r") for line in text.split("\n")]
    for pattern in (
        (ctx.templates / "gitignore.txt").read_text(encoding="utf-8").splitlines()
    ):
        if pattern and not pattern.startswith("#") and pattern not in present:
            text += (
                ("" if text == "" or text.endswith("\n") else newline)
                + pattern
                + newline
            )
    return path, text.encode("utf-8")


def claude_manifest(manifest):
    """The Claude manifest derived from plugin.json."""
    derived = {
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
    display = manifest.get("extensions", {}).get("com.openai", {}).get("interface", {})
    if display.get("displayName"):
        derived["displayName"] = display["displayName"]
    return derived


def catalog_files(root, config):
    """The catalogs of both hosts, derived from marketplace.json. The caller checked the structure of its entries."""
    claude = {
        "name": config["name"],
        "owner": config["owner"],
        "metadata": {"description": config["displayName"]},
        "plugins": [],
    }
    codex = {
        "name": config["name"],
        "interface": {"displayName": config["displayName"]},
        "plugins": [],
    }
    for entry in config["plugins"]:
        source = {"source": "url", "url": entry["repository"]}
        claude["plugins"].append(
            {
                "name": entry["name"],
                "source": source,
                "description": entry["description"],
                "displayName": entry["displayName"],
            }
        )
        codex["plugins"].append(
            {
                "name": entry["name"],
                "source": source,
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }
        )
    return {
        root / ".claude-plugin/marketplace.json": encode(claude),
        root / ".agents/plugins/marketplace.json": encode(codex),
    }


def checkout_path(base, value):
    path = Path(value).expanduser()
    return Path(os.path.abspath(path if path.is_absolute() else base / path))


def market_identity(path):
    if (
        path / "plugin.json"
    ).exists():  # a plugin repository is no marketplace, whatever else it holds (R21)
        raise failure(
            "plugin_not_marketplace",
            detail="A plugin repository cannot become a marketplace",
            path=path,
        )
    if not (path / "marketplace.json").is_file():
        raise failure("marketplace_missing", path=path)
    config = read(path / "marketplace.json")
    if not isinstance(config.get("name"), str) or not config["name"].strip():
        raise failure(
            "marketplace_unnamed",
            detail="The marketplace needs a name in marketplace.json to be associated: "
            + str(path / "marketplace.json"),
            path=path,
        )
    return {"name": config["name"]}


def plugin_entry(manifest, url):
    return {
        "name": manifest["name"],
        "displayName": manifest.get("extensions", {})
        .get("com.openai", {})
        .get("interface", {})
        .get("displayName", manifest["name"]),
        "description": manifest["description"],
        "repository": url + ".git",
    }


def marketplace_local(market):
    """The ignored checkout mapping of a marketplace with its `sources` (plugin name to folder); another form is rejected
    before any write, as `verify` does."""
    path = market / ".local/marketplace.json"
    local = read(path, {})
    sources = local.get("sources", {})
    if not isinstance(sources, dict) or not all(
        isinstance(value, str) and value for value in sources.values()
    ):
        raise failure("LOCAL_SOURCES_INVALID", path=path)
    return local, sources


def check_distribution(root):
    """Name the cause of an unsupported distribution key to the person; the structure check rejects it as well."""
    path = root / "plugin.json"
    extensions = read(path, {}).get("extensions", {})
    other = sorted(
        key
        for key in extensions
        if key.endswith(".distribution") and key != "io.draftmode.distribution"
    )
    if other:
        raise failure("unsupported_distribution", path=path, key=", ".join(other))

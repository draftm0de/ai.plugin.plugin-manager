#!/usr/bin/env python3
"""Generate or validate host catalogs from marketplace.json and local plugin manifests."""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/_shared/scripts"))
import messages_base

ROOT = Path(__file__).resolve().parents[1]


class Failure(messages_base.Failure, ValueError):
    """A failure with a message code; still a ValueError for callers that catch one."""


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


def expected(root=ROOT, config=None):
    where = str(root / "marketplace.json")
    config = (
        config
        if config is not None
        else strict_json((root / "marketplace.json").read_text(), where)
    )
    if not isinstance(config, dict):
        raise Failure("FILE_FORMAT_UNSUPPORTED", path=where)
    for key in ("name", "owner", "displayName", "plugins"):  # what the catalogs are made of
        if key not in config:
            raise Failure("FILE_FORMAT_UNSUPPORTED", path=where)
    if "version" in config:
        raise Failure("MARKETPLACE_VERSION_PINNED", path=where)
    if not (
        isinstance(config["name"], str)
        and isinstance(config["displayName"], str)
        and isinstance(config["owner"], dict)
        and isinstance(config["plugins"], list)
        and all(isinstance(entry, dict) for entry in config["plugins"])
    ):
        raise Failure(
            "FILE_FORMAT_UNSUPPORTED", path=where
        )  # a field of the wrong type is a content this version does not read
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", config["name"]):
        raise Failure("MARKETPLACE_NAME_INVALID", path=where)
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
    seen = set()
    for entry in config["plugins"]:
        if "version" in entry:
            raise Failure("MARKETPLACE_VERSION_PINNED", path=where)
        if "path" in entry:
            raise Failure("MARKETPLACE_ENTRY_EMBEDDED", path=where)
        if set(entry) - {"name", "displayName", "description", "repository"}:
            raise Failure("MARKETPLACE_ENTRY_FIELDS", path=where)
        if "repository" not in entry:
            raise Failure("MARKETPLACE_ENTRY_REPOSITORY", path=where)
        repository = entry["repository"]
        if not isinstance(repository, str):
            raise Failure("MARKETPLACE_ENTRY_REPOSITORY", path=where)
        if not re.fullmatch(
            r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git", repository
        ):
            raise Failure("MARKETPLACE_ENTRY_REPOSITORY", path=where)
        if any(key not in entry for key in ("name", "description", "displayName")):
            raise Failure("FILE_FORMAT_UNSUPPORTED", path=where)
        name = entry["name"]
        description = entry["description"]
        display_name = entry["displayName"]
        if not all(isinstance(value, str) for value in (name, description, display_name)):
            raise Failure("FILE_FORMAT_UNSUPPORTED", path=where)
        claude_source = {"source": "url", "url": repository}
        codex_source = {"source": "url", "url": repository}
        if name in seen or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise Failure("MARKETPLACE_ENTRY_NAME", path=where)
        seen.add(name)
        claude["plugins"].append(
            {
                "name": name,
                "source": claude_source,
                "description": description,
                "displayName": display_name,
            }
        )
        codex["plugins"].append(
            {
                "name": name,
                "source": codex_source,
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }
        )
    return {".claude-plugin/marketplace.json": claude, ".agents/plugins/marketplace.json": codex}


def sync(check=False):
    drift = []
    files = expected(ROOT)
    for relative, data in files.items():
        path = ROOT / relative
        if any(part.is_symlink() for part in (path, *path.parents)):
            raise Failure("CATALOG_LINK", path=str(path))
        if not check:  # every target is judged before the first write
            for parent in path.parents:
                if parent.exists() and not parent.is_dir():
                    raise Failure("LANGUAGE_PATH_CONFLICT", path=str(parent))
            if path.exists() and not path.is_file():
                raise Failure("SOURCE_NOT_REGULAR", path=str(path))
        if not path.is_file() or strict_json(path.read_text(), str(path)) != data:
            drift.append(relative)
    if check and drift:
        raise Failure("CATALOG_STALE", files=", ".join(drift))
    if not check:
        write(
            [
                (
                    ROOT / relative,
                    (json.dumps(files[relative], ensure_ascii=False, indent=2) + "\n").encode(
                        "utf-8"
                    ),
                )
                for relative in drift
            ]
        )
    return {"valid": True, "updated": drift}


def replace(path, content):
    """Write a file in one step through a temporary file beside it, which never stays; an existing file keeps its mode."""
    if path.exists():
        mode = path.stat().st_mode & 0o777
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(content)
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def write(contents):
    """Write all catalogs or none: when a write fails, the former contents come back and the folders this call created go."""
    done, created = [], []
    try:
        for path, content in contents:
            previous = path.read_bytes() if path.exists() else None
            created += [folder for folder in reversed(path.parents) if not folder.exists()]
            path.parent.mkdir(parents=True, exist_ok=True)
            replace(path, content)
            done.append((path, previous))
    except OSError as exc:
        restored = True
        for path, previous in reversed(done):
            try:
                if previous is None:
                    path.unlink()
                else:
                    replace(path, previous)
            except OSError:
                restored = False
        for folder in reversed(created):
            try:
                folder.rmdir()
            except FileNotFoundError:
                pass
            except OSError:
                restored = False
        raise Failure("UNKNOWN", changed="none" if restored else "unsure") from exc


def main(argv, out, err):
    """The command frame prints a failure as its finished message; this tool is no skill, so the message names no call."""

    def configure(parser):
        parser.add_argument("action", choices=["check", "sync"])

    def body(args, language, out):
        out.write(json.dumps(sync(args.action == "check"), indent=2) + "\n")

    skill = next((word for word in argv if word in ("check", "sync")), "sync")
    return messages_base.run(
        skill,
        argv,
        None,
        out,
        err,
        configure,
        body,
        messages_base.Texts(ROOT / "skills/_shared/messages"),
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))

"""Read-only checksums over resolved delivery selections."""

import json
import re
from hashlib import sha256
from pathlib import PureWindowsPath

from ..engine import Failure
from .source import reader


def _excluded(path, *, directory=False):
    if not isinstance(path, str) or "\\" in path or "\x00" in path or PureWindowsPath(path).drive:
        raise Failure("checksum_input")
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise Failure("checksum_input")
    path.encode("utf-8")
    directories = parts if directory else parts[:-1]
    if any(part in (".git", "__pycache__") for part in directories):
        return True
    return not directory and (
        parts[-1] in (".DS_Store", "Thumbs.db") or parts[-1].endswith((".pyc", ".pyo"))
    )


def _normalize(data):
    if b"\x00" in data:
        return data
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return data.replace(b"\r\n", b"\n")


def _measure(entries, read):
    if not isinstance(entries, list):
        raise Failure("checksum_input")
    records = {}
    for entry in entries:
        flags = {"temporary", "installation_record"}
        if not isinstance(entry, dict) or any(
            not isinstance(entry.get(key, False), bool) for key in flags
        ):
            raise Failure("checksum_input")
        target = entry.get("target")
        kind = entry.get("type")
        if any(entry.get(key) for key in flags) or _excluded(target, directory=kind == "bundle"):
            continue
        executable = entry.get("executable", False)
        fields = entry.keys() - {"target", "type"} - flags
        if kind == "bundle" and fields == {"entries"}:
            digest = _measure(entry["entries"], read)["digest"]
        elif kind in ("file", "section") and fields <= {"source", "executable"}:
            source = entry.get("source")
            if _excluded(source):
                continue
            if not isinstance(executable, bool):
                raise Failure("checksum_input")
            digest = sha256(_normalize(read(source))).hexdigest()
        else:
            raise Failure("checksum_input")
        if target in records:
            raise Failure("checksum_input")
        records[target] = {
            "target": target,
            "type": kind,
            "executable": executable,
            "digest": digest,
        }
    ordered = [records[key] for key in sorted(records)]
    data = json.dumps(ordered, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"entries": ordered, "digest": sha256(data.encode("utf-8")).hexdigest()}


def checksum(context, entries):
    """Measure one resolved selection without discovering additional sources."""
    try:
        return _measure(entries, reader(context))
    except (UnicodeError, RecursionError) as exc:
        raise Failure("checksum_input") from exc


def _side(context, value):
    if isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value):
        return value, None
    result = checksum(context, value)
    return result["digest"], {item["target"]: item for item in result["entries"]}


def compare(context, before, after):
    """Return only the differences supported by both supplied sides."""
    if before is None or after is None:
        return {"available": False}
    left, old = _side(context, before)
    right, new = _side(context, after)
    result = {"available": True, "equal": left == right}
    if old is not None and new is not None:
        result.update(
            added=sorted(new.keys() - old.keys()),
            removed=sorted(old.keys() - new.keys()),
            changed=sorted(key for key in old.keys() & new.keys() if old[key] != new[key]),
        )
    return result

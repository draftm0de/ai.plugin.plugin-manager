"""Provision a standalone consumer and resolved inputs for checksum tests."""

import shutil

from tests.support.bundle import ROOT, plugin
from tests.support.ensure_fixture import MESSAGES_FILES, PROVISIONING_FILES


def portable(root):
    bundle = plugin(root)
    for relative in (*MESSAGES_FILES, *PROVISIONING_FILES):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    shutil.copyfile(ROOT / "tests/fixtures/provisioning/consumer.py", root / "consumer.py")
    return bundle / "run.py"


def entry(path, **changes):
    return {"target": path, "type": "file", "source": path, **changes}


def excluded(root, data):
    items = []
    for name in (
        "__pycache__/x",
        ".git/index",
        "x.pyc",
        "x.pyo",
        ".DS_Store",
        "Thumbs.db",
        "installed.json",
        "update-work",
    ):
        source = f"sub/{name}"
        path = root / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if name == "update-work":
            items.append(entry(source, temporary=True))
        elif name == "installed.json":
            items.append(entry(source, installation_record=True))
        else:
            items.extend([entry(source, target=f"alias/{len(items)}"), entry(source, source="ok")])
    return items


def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        info = path.lstat()
        content = path.read_bytes() if path.is_file() else None
        result[path] = content, info.st_mode, info.st_mtime_ns, info.st_uid, info.st_gid
    return result

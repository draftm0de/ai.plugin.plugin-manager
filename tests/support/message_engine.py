"""Assemble the portable bundle and an independent consumer with example data."""

import json
import shutil

from tests.support.bundle import ROOT, plugin
from tests.support.ensure_fixture import MESSAGES_FILES

FIXTURE = ROOT / "tests/fixtures/message_engine"
CATALOG = "skills/_shared/messages/plugin"


def consumer(root, labels=None):
    bundle = plugin(root)
    for relative in MESSAGES_FILES:
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    shutil.copyfile(FIXTURE / "example.py", root / "example.py")
    folder = root / CATALOG
    folder.mkdir(parents=True)
    for source in FIXTURE.glob("*.json"):
        data = json.loads(source.read_text(encoding="utf-8"))
        if labels and source.stem in labels:
            data["labels"]["file"] = labels[source.stem]
        (folder / source.name).write_text(json.dumps(data), encoding="utf-8")
    return bundle

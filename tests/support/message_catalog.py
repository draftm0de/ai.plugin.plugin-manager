"""Recreate the single-catalog consumer using the same shipped wording as the split one."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def single_catalog(folder):
    source = ROOT / "skills/_shared/messages"
    for filename in ("en.json", "de.json", "neutral.json"):
        data = json.loads((source / "plugin" / filename).read_text(encoding="utf-8"))
        checks = json.loads((source / "verify" / filename).read_text(encoding="utf-8"))
        for section, entries in checks.items():
            data.setdefault(section, {}).update(entries)
        (folder / filename).write_text(json.dumps(data), encoding="utf-8")
    return folder

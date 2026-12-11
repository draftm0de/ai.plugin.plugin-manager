"""Plugin Manager test suite; tests/README.md describes its structure.

The runtime scripts are imported by their own names, as their entry files do; the folders they live in are put on the
import path once, here."""

import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
for folder in (
    "skills/modify/scripts",
    "skills/skill/scripts",
    "skills/setup/scripts",
    "skills/_shared/scripts/verify",
    "skills/_shared/scripts",
    "skills/_plugins/plugin-manager",
    "skills/_plugins/plugin-manager/ensure",
):
    if str(ROOT / folder) not in sys.path:
        sys.path.insert(0, str(ROOT / folder))

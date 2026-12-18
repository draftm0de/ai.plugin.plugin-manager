"""Isolated plugins, with the local launcher only unless legacy modules are requested."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from tests.support.ensure_fixture import LOCAL_ONLY, MODULES, RUNTIME

ROOT = Path(__file__).resolve().parents[2]


def previous_marker(bundle):
    shutil.copyfile(ROOT / "tests/fixtures/bundle/previous.json", bundle / "bundle.json")


def plugin(root, legacy=False):
    for relative in (*LOCAL_ONLY, *(RUNTIME if legacy else ())):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    (root / "plugin.json").write_text(json.dumps({"name": root.name}))
    return root / MODULES


def launch(bundle, cwd, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(bundle / "run.py"), *args],
        check=False,
        cwd=cwd,
        capture_output=True,
        text=True,
    )

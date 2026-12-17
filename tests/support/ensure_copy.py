"""A copy of the plugin for the real `ensure`, for tests whose target folder lies in their temporary folder.

`ensure` refuses a target below its own plugin root, and finds that root from the location of the script. Where the
temporary folder lies below the repository (the test run sets it below `.runs/`), the repository is an ancestor of every
target. The test therefore runs the script of a copy of the plugin that lies in a temporary folder of its own, next to
and never above the target. The copy holds everything below `skills/` and the manifests, so the script reads the same
templates, texts and modules as in the checkout."""

import shutil
import tempfile
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SCRIPT = "skills/_plugins/plugin-manager/ensure/ensure.py"
SKIPPED = shutil.ignore_patterns("__pycache__", ".DS_Store")


def install(test):
    """The `ensure.py` of a fresh copy of this checkout's plugin; the copy is removed when the test ends."""
    temp = tempfile.TemporaryDirectory()
    test.addCleanup(temp.cleanup)
    plugin = Path(temp.name).resolve() / "ensure-plugin"
    shutil.copytree(ROOT / "skills", plugin / "skills", ignore=SKIPPED)
    for manifest in ("plugin.json", ".claude-plugin", ".codex-plugin"):
        source = ROOT / manifest
        if source.is_dir():
            shutil.copytree(source, plugin / manifest, ignore=SKIPPED)
        elif source.is_file():
            shutil.copy2(source, plugin / manifest)
    return plugin / SCRIPT

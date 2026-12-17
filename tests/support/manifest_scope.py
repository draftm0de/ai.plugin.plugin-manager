"""Plugin manifests above a temporary folder, hidden from a lookup that walks up the folder tree.

`plugin_name_from` looks for a manifest in every ancestor of a file. The test run puts the temporary folder below the
repository (`.runs/`), so the manifest of the checkout always lies above it. A test that wants a tree without any
manifest hides what lies above its own folder; what lies inside stays real."""

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

NAMES = ("plugin.json",)


@contextmanager
def only_inside(root):
    """Within the block, a plugin.json outside `root` does not exist for `Path.is_file`."""
    root = Path(root).resolve()
    real = Path.is_file

    def is_file(path, *args, **kwargs):
        if path.name in NAMES and root not in path.resolve().parents:
            return False
        return real(path, *args, **kwargs)

    with patch.object(Path, "is_file", is_file):
        yield

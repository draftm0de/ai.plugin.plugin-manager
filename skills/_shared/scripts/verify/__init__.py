"""The checks of scripts/verify/ as one package for the Manager's own skills and generator (not delivered to repositories,
which call the single scripts)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the shared scripts folder (locations)

import structure  # noqa: E402
from locations import given  # noqa: E402
from common import NAME, kind_of, read, safe, skeleton_marker, strict_json  # noqa: E402,F401
from conventions import conventions  # noqa: E402
from scope import scope_review  # noqa: E402,F401
from standards import STANDARDS, standards  # noqa: E402,F401
from structure import local_configuration, marketplace  # noqa: E402,F401


def managed_files(kind, locations=None):
    """The files of the kind with their hashes, from the manifests of the data given; None when the kind has no manifest."""
    path = given(locations).manifests / (kind + '.sync.json')
    return strict_json(path.read_text(encoding='utf-8')).get('files', {}) if path.is_file() else None


def plugin(root, locations=None):
    """Structure, standards and conventions of one plugin."""
    result = structure.plugin(root)
    standards(root, 'plugin', managed_files('plugin', locations))
    conventions(root)
    return result


def verify(source, kind='auto', locations=None):
    def further(root, selected):
        standards(root, selected, managed_files(selected, locations))
        if selected == 'plugin':
            conventions(root)
    return structure.verify(source, kind, also=(further,))

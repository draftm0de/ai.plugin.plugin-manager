"""The explicit context of the Manager's own runtime scripts: where the data they read from their parent lies.

No script keeps a location in a module global: every function that reads templates or manifests receives a `Locations`
as its last parameter `locations`. Production passes nothing and gets the default (the folders of this plugin); code
callers, tests included, pass their own data. The shipped command lines have no option for it. The scripts folders are code
and always come from this plugin, never from the data given."""
from pathlib import Path


class Locations:
    """data: the parent data (manifests, templates), `skills/_shared` by default; scripts: the code of the shared scripts and
    setup_scripts: the code of the setup state helper, both always of this plugin."""

    def __init__(self, data=None):
        self.scripts = Path(__file__).resolve().parent  # skills/_shared/scripts
        self.setup_scripts = self.scripts.parents[1] / 'setup' / 'scripts'
        self.data = Path(data).resolve() if data is not None else self.scripts.parent
        self.templates = self.data / 'templates'
        self.manifests = self.data / 'manifests'


def given(locations):
    """The context a function was given, else the default."""
    return locations if locations is not None else Locations()

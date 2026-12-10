"""The checks as one package for the skills that look at a repository before they change it."""

# The entry file that imports this package puts the shared scripts folder and the folder of the checks on the import path.
import structure
from common import NAME, kind_of, read, safe, skeleton_marker, strict_json
from structure import local_configuration, marketplace

__all__ = [
    "NAME",
    "kind_of",
    "local_configuration",
    "marketplace",
    "read",
    "safe",
    "skeleton_marker",
    "strict_json",
    "structure",
]

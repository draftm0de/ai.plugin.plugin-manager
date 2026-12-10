"""The checks of scripts/verify/ as one package for the Manager's own skills and generator (not delivered to repositories,
which call the single scripts)."""

# The entry file that imports this package puts the shared scripts folder and the folder of the checks on the import path.
import structure
from common import NAME, kind_of, read, safe, skeleton_marker, strict_json
from conventions import conventions
from standards import STANDARDS, standards
from structure import local_configuration, marketplace

__all__ = [
    "NAME",
    "STANDARDS",
    "conventions",
    "kind_of",
    "local_configuration",
    "marketplace",
    "read",
    "safe",
    "skeleton_marker",
    "standards",
    "strict_json",
    "structure",
]


def managed_files(kind, *, ctx):
    """The files of the kind with their hashes, from the manifests of the data given; None when the kind has no manifest."""
    path = ctx.manifests / (kind + ".sync.json")
    return (
        strict_json(path.read_text(encoding="utf-8"), path).get("files", {})
        if path.is_file()
        else None
    )


def plugin(root, *, ctx):
    """Structure, standards and conventions of one plugin."""
    result = structure.plugin(root)
    standards(root, "plugin", managed_files("plugin", ctx=ctx))
    conventions(root)
    return result


def verify(source, kind="auto", *, ctx, language="en"):
    def further(root, selected):
        standards(root, selected, managed_files(selected, ctx=ctx))
        if selected == "plugin":
            conventions(root)

    return structure.verify(source, kind, also=(further,), texts=ctx.texts, language=language)

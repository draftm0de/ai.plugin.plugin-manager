"""Target folder detection and classification of unconfigured folders."""

import os
from pathlib import Path

from . import evidence_files, fsafe, preferences
from .constants import (
    BASE_ENTRIES,
    NAME,
    OLD_LOCK_PATH,
    PROJECT_ENTRIES,
    failure,
    from_language_helper,
)


def classify_unconfigured(ctx, root):
    """Accept a folder without plugin.json only if it holds nothing but Git and IDE folders, project metadata and the managed CLAUDE.md.

    .git and .idea are only checked for being real directories, never opened or read."""
    names = sorted(os.listdir(root))
    fresh_entries = set(BASE_ENTRIES) | {path.split("/")[0] for path in ctx.managed_files}
    others = [n for n in names if n not in fresh_entries]
    if others:
        raise failure(
            "other_content",
            root,
            "Folder has other content and is not an initializable plugin folder: "
            + ", ".join(others),
        )
    for entry in (".git", ".idea"):
        if entry in names:
            fsafe.check_chain(root, entry, "dir")
    if "CLAUDE.md" in names:
        fsafe.check_chain(
            root, "CLAUDE.md", "file"
        )  # a regular file; its content is never read or changed here
    if ".gitignore" in names:
        preferences.read_ignore(
            root
        )  # regular, non-symlink, UTF-8; content is preserved and only extended later
    if ".project" in names:
        fsafe.check_chain(root, ".project", "dir")
        inner = sorted(os.listdir(root / ".project"))
        extra = [n for n in inner if n not in PROJECT_ENTRIES]
        if extra:
            raise failure(
                "other_content",
                root,
                "Folder has other content and is not an initializable plugin folder: .project/"
                + ", .project/".join(extra),
            )
        try:
            preferences.load_language_helper(ctx).preference(
                root
            )  # validates the stored preference without writing
        except (ValueError, OSError) as exc:
            raise from_language_helper(exc) from exc
    return names


def product_name(root, filename):
    """Name of an existing root plugin.json/marketplace.json or None when absent."""
    if fsafe.check_chain(root, filename, "file") == "missing":
        return None
    try:
        manifest = fsafe.strict_json(fsafe.read_regular(root, filename).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise failure(
            "unsupported_format", root / filename, "Invalid " + filename + ": " + str(exc)
        ) from exc
    name = manifest.get("name") if isinstance(manifest, dict) else None
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise failure("unsupported_format", root / filename, filename + " needs a valid name")
    return name


def refuse_existing_plugin(ctx, target):
    """Write-free answer to: may a new plugin be created in the folder? A root plugin.json is a product that is never taken over."""
    root, _, _ = detect_target(ctx, target)
    if fsafe.check_chain(root, "plugin.json", "file") != "missing":
        raise failure(
            "product_exists",
            root / "plugin.json",
            "A root plugin.json exists; an existing plugin is not created again",
        )
    if fsafe.check_chain(root, "marketplace.json", "file") != "missing":
        raise failure(
            "marketplace_in_plugin_folder",
            root / "marketplace.json",
            "A root marketplace.json exists; a plugin is not created in a marketplace folder",
        )
    return {"operation": "product", "ok": True, "target": str(root), "plugin_json": "missing"}


def detect_target(ctx, target, allow_unconfigured=True):
    """Return (root, artifact name or None, state). state is the configured kind (plugin|marketplace) from the
    configuration evidence of the running plugin, otherwise 'unconfigured'. A root plugin.json/marketplace.json
    is a product, never evidence."""
    path = Path(target).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    if path.is_symlink():
        raise failure("link_in_path", path, "Target is a symlink; select the real directory")
    root = path.resolve()
    if not root.is_dir():
        raise failure("folder_missing", root, "Target directory does not exist")
    if root == ctx.manager_root:
        raise failure(
            "manager_target",
            root,
            "The installation of the running Plugin Manager is not a setup target",
        )
    if fsafe.check_chain(root, OLD_LOCK_PATH, "file") != "missing":
        raise failure(
            "unsupported_format",
            root / OLD_LOCK_PATH,
            "Unsupported former skeleton lock location; use "
            + ctx.lock_path
            + ". Existing data preserved, no migration",
        )
    evidence = evidence_files.read_evidence(ctx, root)
    products = {k: product_name(root, v["product"]) for k, v in ctx.kinds.items() if v["product"]}
    if evidence is None:
        ctx.use_kind(
            None
        )  # the skeleton depends on the kind, which only the configuration evidence names
        if all(name is None for name in products.values()):
            classify_unconfigured(ctx, root)
        return root, None, "unconfigured"
    kind = evidence["kind"]
    for other, name in products.items():
        if other != kind and name is not None and ctx.kinds[kind]["product"]:
            raise failure(
                "identity_differs",
                root / ctx.kinds[other]["product"],
                "Configured as " + kind + ", but the folder holds a " + ctx.kinds[other]["product"],
            )
    ctx.use_kind(kind)
    return root, evidence["artifact"], kind

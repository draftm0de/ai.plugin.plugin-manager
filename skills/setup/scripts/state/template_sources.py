"""Template sources of the synced files, checked against the recorded hashes."""

import importlib.util
import os
from pathlib import Path

from runtime_context import Failure

from . import fsafe
from .constants import HASH_HINT, failure


def template_rule(ctx):
    """The rule `counts(parts)` of the check script `verify/hashes.py`, the one place that says which entries of sync/ are template
    files, so that setup and verify never judge the folder differently."""
    spec = importlib.util.find_spec(
        "verify.hashes"
    )  # found on the path the entry file set; a fresh instance per call
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.counts


def load_templates(ctx):
    """Read the template sources of the synced files and check them against the recorded hashes. Paths in the
    removed list of the sync file are tombstones (value None: source removed in the parent); a missing or
    deviating source of a listed file, an unlisted file, a missing/invalid template base, symlinks, wrong types
    and read errors are conflicts, never removals."""
    if not ctx.managed_files:
        return {}
    base = ctx.source_root / ctx.template_base
    if ctx.sync_file:  # a kind without synced files needs no sync/ folder
        try:
            if fsafe.check_chain(ctx.source_root, ctx.template_base, "dir") == "missing":
                raise failure(
                    "template_base", detail="Template base is missing: " + str(base) + HASH_HINT
                )
        except Failure as error:
            if error.code == "template_base":
                raise
            raise failure(
                "template_base", detail="Template base invalid: " + error.facts.get("detail", "")
            ) from error
    result = {}
    removed = [r for r in ctx.managed_files if r not in ctx.sync_file]
    for relative in ctx.managed_files:
        if relative in removed:
            result[relative] = None  # tombstone: source removed in the parent
            continue
        source = ctx.template_base + "/" + relative
        try:
            if fsafe.check_chain(ctx.source_root, source, "file") == "missing":
                raise failure(
                    "template_base",
                    detail="Template source of " + relative + " is missing" + HASH_HINT,
                )
            path = ctx.source_root / source
            data = path.read_bytes()
        except Failure as error:
            if error.code == "template_base":
                raise
            raise failure(
                "template_base",
                detail="Template source " + relative + " invalid: " + error.facts.get("detail", ""),
            ) from error
        except OSError as exc:
            raise failure(
                "template_base",
                detail="Template source " + relative + " unreadable: " + (exc.strerror or str(exc)),
            ) from exc
        if fsafe.sha256(data) != ctx.sync_file[relative]["sha256"]:
            raise failure(
                "template_base",
                detail="Template source "
                + relative
                + " differs from its recorded hash"
                + HASH_HINT,
            )
        result[relative] = (data, ctx.sync_file[relative]["executable"])
    counts = template_rule(ctx)
    unlisted = []
    for current, directories, names in (
        os.walk(ctx.source_root / ctx.template_base) if base.is_dir() else ()
    ):
        for entry in [*directories, *names]:
            full = Path(current) / entry
            relative = str(full.relative_to(ctx.source_root / ctx.template_base))
            if full.is_symlink():
                raise failure("template_base", detail="Symlink in the template base: " + relative)
            if entry in names and counts(Path(relative).parts) and relative not in ctx.sync_file:
                unlisted.append(relative)
    if unlisted:
        raise failure(
            "template_base",
            detail="Unlisted file(s) in sync/: " + ", ".join(sorted(unlisted)) + HASH_HINT,
        )
    return result

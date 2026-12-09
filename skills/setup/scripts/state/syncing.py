"""The explicit keep/adopt/delete decision for one managed file."""

import os
import stat

from . import detection, fsafe, inspection, journal, messages, skeleton, skeleton_lock
from .constants import SHA256, failure, failure_of


def sync(ctx, target, decision, relative, expected_source, expected_local):
    """Apply ONE explicit decision for a managed file, for exactly the shown hashes.

    Content decisions (source and local differ): keep records the current pair, adopt replaces the file by the
    template (mode kept). Removal decisions (source removed in the parent): keep records {source_hash: null,
    local_hash}, delete removes the verified file, its lock entry and then only empty parent folders.
    For removal decisions the expected source is the literal `removed`."""
    root, name, state = detection.detect_target(ctx, target, allow_unconfigured=True)
    if state == "unconfigured":
        raise failure(
            "not_configured",
            detail="Configure first: the skeleton depends on the configured kind (plugin or marketplace)",
        )
    plan = inspection.inspect(
        ctx, root, None
    )  # all technical conflicts (including an old lock format) end here, before writes
    if not SHA256.fullmatch(expected_local or "") or not (
        expected_source == "removed" or SHA256.fullmatch(expected_source or "")
    ):
        raise failure(
            "ARGS_INVALID",
            detail='Expected hashes must be 64 lowercase hex characters (source: or "removed")',
        )
    if relative not in ctx.managed_files:
        raise failure("ARGS_INVALID", detail="Not a managed file: " + relative)
    item = next(
        (d for d in plan["decisions"] + plan["removals"]["decisions"] if d["path"] == relative),
        None,
    )
    if (
        item is None and decision == "adopt"
    ):  # R45: a file kept on purpose may be taken back at any time
        item = next(
            (
                dict(kept, kind="content")
                for kept in inspection.kept_files(ctx, root, plan)
                if kept["path"] == relative
            ),
            None,
        )
    if item is None:
        raise failure(
            "no_decision", relative, "No decision is open for this file; check status again"
        )
    if (item["source_hash"] or "removed", item["local_hash"]) != (expected_source, expected_local):
        raise failure(
            "stale_decision",
            relative,
            "The decision was made for a different source/local pair; check status again",
        )
    if decision not in (("keep", "adopt") if item["kind"] == "content" else ("keep", "delete")):
        raise failure(
            "ARGS_INVALID",
            detail="This decision is not valid for a " + item["kind"] + " question: " + relative,
        )
    destination = root / relative
    created_dirs, removed_files, removed_dirs = [], [], []
    file_changed = lock_changed = False
    evidence = None
    project_existed = os.path.lexists(root / ".project")
    changes = journal.Journal()
    try:
        if decision == "adopt":
            template = plan["templates"][relative][0]
            local = destination.read_bytes()
            mode = stat.S_IMODE(
                os.lstat(destination).st_mode
            )  # modes of existing files are not changed
            if not fsafe.replace_if_unchanged(destination, template, mode, local):
                raise failure(
                    "changed_meanwhile",
                    root / relative,
                    relative + " changed while adopting; nothing was replaced",
                )
            changes.note(destination, journal.file(mode, local), journal.file(mode, template))
            file_changed = True
            if destination.read_bytes() != template:
                raise failure(
                    "content_differs",
                    root / relative,
                    "Replaced content does not match template: " + relative,
                )
            evidence = skeleton_lock.pair(item["source_hash"], item["source_hash"])
        elif decision == "delete":
            skeleton.remove_managed_file(
                root,
                relative,
                item["local_hash"],
                plan["needed_dirs"],
                removed_files,
                removed_dirs,
                changes,
            )
            lock_changed = skeleton_lock.write_lock(ctx, root, {}, (relative,), changes)
        else:
            evidence = skeleton_lock.pair(item["source_hash"], item["local_hash"])
        if evidence is not None:
            skeleton.ensure_plugin_dir(ctx, root, created_dirs, changes)
            lock_changed = skeleton_lock.write_lock(ctx, root, {relative: evidence}, (), changes)
    except (OSError, ValueError) as exc:  # a coded failure is a ValueError
        raise failure_of(exc, changes.rollback()) from exc
    file_changed = file_changed or bool(removed_files)  # derived from what was actually deleted
    if (
        not project_existed
        and os.path.isdir(root / ".project")
        and root / ".project" not in created_dirs
    ):
        created_dirs.append(
            root / ".project"
        )  # same type as ensure_directory() appends: reported once
    return {
        "operation": "sync",
        "ok": True,
        "state": state,
        "target": str(root),
        "plugin": name,
        "decision": decision,
        "path": relative,
        "changed": {"file": file_changed, "lock": lock_changed},
        "recorded": evidence if lock_changed else None,
        "result_message": messages.write_result(
            updated=[relative] if decision == "adopt" and file_changed else (),
            removed=removed_files,
            language=messages.language_for(root),
            context=ctx.shared,
        ),
        "removed": {"files": removed_files, "directories": removed_dirs},
        "created": {"files": [], "directories": [str(d.relative_to(root)) for d in created_dirs]},
        "next": "status",
        "target_code_executed": False,
    }

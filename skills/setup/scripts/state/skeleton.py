"""The setup flow: missing skeleton files, evidence and the automatic removals."""

import os
import stat
from pathlib import Path

from . import detection, fsafe, inspection, journal, preferences, reporting, skeleton_lock
from .constants import failure, failure_of


def ensure_directory(path, created, changes):
    count = len(created)
    fsafe.ensure_directory(path, created)
    if len(created) > count:
        changes.note(path, None, journal.DIRECTORY)


def ensure_plugin_dir(ctx, root, created, changes):
    for relative in (".project", ".project/plugins", ".project/plugins/" + ctx.plugin):
        ensure_directory(root / relative, created, changes)


def setup(ctx, target, requested_language=None):
    root, name, state = detection.detect_target(ctx, target, allow_unconfigured=True)
    if state == "unconfigured":
        raise failure(
            "not_configured",
            detail="Configure first: the skeleton depends on the configured kind (plugin or marketplace)",
        )
    plan = inspection.inspect(
        ctx, root, requested_language
    )  # fresh check immediately before any write; conflicts end here
    templates, files = plan["templates"], dict(plan["files"])
    preference = plan["preference"]
    chosen = preference["operator_language"] or requested_language
    created_files, created_dirs, unverified = [], [], []
    removed_files, removed_dirs, updated_files = [], [], []
    ignore = {"rule_present": preferences.has_rule(plan["ignore_text"]), "changed": False}
    saved = lock_changed = False
    project_existed = os.path.lexists(root / ".project")
    changes = journal.Journal()
    try:
        for relative in plan["directories"]:
            ensure_directory(root / relative, created_dirs, changes)
        if chosen and not preferences.has_rule(plan["ignore_text"]):
            ignore = preferences.add_ignore_rule(root, changes)
        if requested_language and preference["operator_language"] is None:
            preferences.save_language(plan["language"], root, requested_language, changes)
            preference = {"operator_language": requested_language, "needs_choice": False}
            saved = True
        for relative in ctx.managed_files:
            if files.get(relative) != "missing":
                continue
            data, executable = templates[relative]
            destination = root / relative
            if fsafe.copy_new(destination, data, executable):
                changes.note(destination, None, journal.file(fsafe.new_mode(executable), data))
                created_files.append(relative)  # created now, verified below
                files[relative] = "unverified"
                unverified.append(relative)
                if destination.read_bytes() != data:
                    raise failure(
                        "content_differs",
                        root / relative,
                        "Copied content does not match template: " + relative,
                    )
                files[relative] = "identical"
                unverified.remove(relative)
            else:  # appeared between check and copy: never overwrite; re-check type, then classify
                files[relative] = "conflict"
                fsafe.check_chain(root, relative, "file")
                files[relative] = skeleton_lock.classify(
                    fsafe.read_regular(root, relative), data, plan["lock"].get(relative)
                )[0]
        for relative in plan[
            "updates"
        ]:  # an unchanged exact copy of the old source: take the new source
            files[relative] = "conflict"  # stays so if the verification below fails
            fsafe.check_chain(root, relative, "file")
            local = fsafe.read_regular(root, relative)
            if fsafe.sha256(local) != plan["lock"][relative]["local_hash"]:
                raise failure(
                    "stale_decision",
                    relative,
                    "File changed since it was checked; check status again",
                )
            data = templates[relative][0]
            mode = stat.S_IMODE(
                os.lstat(root / relative).st_mode
            )  # modes of existing files are not changed
            if not fsafe.replace_if_unchanged(root / relative, data, mode, local):
                raise failure(
                    "changed_meanwhile",
                    root / relative,
                    relative + " changed while updating; nothing was replaced",
                )
            changes.note(root / relative, journal.file(mode, local), journal.file(mode, data))
            if (root / relative).read_bytes() != data:
                raise failure(
                    "content_differs",
                    root / relative,
                    "Replaced content does not match template: " + relative,
                )
            files[relative] = "identical"
            updated_files.append(relative)
        for relative, file_state in files.items():  # content may have changed since classification
            if file_state != "identical":
                continue
            files[relative] = (
                "conflict"  # stays so unless the file is read successfully as a regular file
            )
            fsafe.check_chain(root, relative, "file")
            current = fsafe.read_regular(root, relative)
            files[relative] = skeleton_lock.classify(
                current, templates[relative][0], plan["lock"].get(relative)
            )[0]
        for relative in plan["removals"][
            "auto"
        ]:  # source removed, local file untouched since it was identical
            files[relative] = "conflict"  # stays so if the verification below fails
            remove_managed_file(
                root,
                relative,
                plan["lock"][relative]["local_hash"],
                plan["needed_dirs"],
                removed_files,
                removed_dirs,
                changes,
            )
            files[relative] = "removed"
        drop = [*plan["removals"]["lock_cleanup"], *removed_files]
        evidence = {
            r: skeleton_lock.pair(fsafe.sha256(templates[r][0]), fsafe.sha256(templates[r][0]))
            for r, file_state in files.items()
            if file_state == "identical"
        }
        if evidence or drop:
            if evidence:
                ensure_plugin_dir(ctx, root, created_dirs, changes)
            lock_changed = skeleton_lock.write_lock(ctx, root, evidence, drop, changes)
    except (OSError, ValueError) as exc:  # a coded failure is a ValueError
        raise failure_of(exc, changes.rollback()) from exc
    if (
        not project_existed
        and os.path.isdir(root / ".project")
        and root / ".project" not in created_dirs
    ):
        created_dirs.append(root / ".project")  # also when only the language helper created it
    plan = dict(plan, files=files, preference=preference)
    return reporting.report(
        ctx,
        "setup",
        root,
        name,
        plan,
        created_files,
        [str(Path(d).relative_to(root)) for d in created_dirs],
        lock_changed,
        ignore,
        saved,
        unverified,
        state,
        removed_files,
        removed_dirs,
        updated_files,
    )


def remove_managed_file(root, relative, expected_hash, needed_dirs, done_files, done_dirs, changes):
    """Delete one verified managed file, then empty parent folders bottom-up with rmdir.

    Only parents of the removed file are considered; folders that are not empty, still needed by the
    current skeleton, links or non-folders stop the cleanup. Nothing is ever deleted recursively."""
    fsafe.check_chain(root, relative, "file")
    data = fsafe.read_regular(root, relative)
    if fsafe.sha256(data) != expected_hash:
        raise failure(
            "stale_decision", relative, "File changed since it was checked; check status again"
        )
    before = journal.file(stat.S_IMODE(os.lstat(root / relative).st_mode), data)
    os.unlink(root / relative)
    changes.note(root / relative, before, None)
    done_files.append(relative)
    parts = relative.split("/")[:-1]
    for count in range(len(parts), 0, -1):
        folder = "/".join(parts[:count])
        info = fsafe.lstat(root / folder)
        if (
            folder in needed_dirs
            or info is None
            or stat.S_ISLNK(info.st_mode)
            or not stat.S_ISDIR(info.st_mode)
            or os.listdir(root / folder)
        ):
            break
        os.rmdir(root / folder)
        changes.note(root / folder, ("dir", stat.S_IMODE(info.st_mode)), None)
        done_dirs.append(folder)

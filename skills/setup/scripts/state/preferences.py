"""Operator language and the ignore rule for its preference file."""

import importlib.util
import json
import os
import stat

from . import detection, fsafe, inspection, journal, messages
from .constants import IGNORE_RULES, failure, failure_of, from_language_helper


def load_language_helper(ctx):
    spec = importlib.util.find_spec(
        "operator_language"
    )  # found on the path the entry file set; a fresh instance per call
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_ignore(root):
    state = fsafe.check_chain(root, ".gitignore", "file")
    if state == "missing":
        return None
    try:
        return fsafe.read_regular(root, ".gitignore").decode("utf-8")
    except UnicodeDecodeError as exc:
        raise failure(
            "unsupported_format", root / ".gitignore", ".gitignore is not valid UTF-8"
        ) from exc


def has_rule(text):
    if text is None:
        return False
    lines = [line.rstrip("\r") for line in text.split("\n")]
    return all(rule in lines for rule in IGNORE_RULES)


def add_ignore_rule(root, changes):
    """Add the missing rules to the CURRENT .gitignore (re-read now, never the planning snapshot)."""
    path = root / ".gitignore"
    for _ in range(3):
        text = read_ignore(root)
        if has_rule(text):
            return {"rule_present": True, "changed": False}
        present = [] if text is None else [line.rstrip("\r") for line in text.split("\n")]
        missing = [rule for rule in IGNORE_RULES if rule not in present]
        if text is None:
            body, mode = (
                "".join(rule + "\n" for rule in missing).encode(),
                0o666 & ~fsafe.current_umask(),
            )
        else:
            newline = "\r\n" if "\r\n" in text else "\n"
            addition = ("" if text == "" or text.endswith("\n") else newline) + "".join(
                rule + newline for rule in missing
            )
            body, mode = (text + addition).encode("utf-8"), stat.S_IMODE(os.stat(path).st_mode)
        replaced = None if text is None else text.encode("utf-8")
        if fsafe.replace_if_unchanged(path, body, mode, replaced):
            changes.note(
                path,
                None if replaced is None else journal.file(mode, replaced),
                journal.file(mode, body),
            )
            return {"rule_present": True, "changed": True, "created": text is None}
    raise failure(
        "changed_meanwhile", path, ".gitignore kept changing during setup; nothing was overwritten"
    )


def save_language(helper, root, language, changes):
    folder, path = root / ".project", root / ".project/operator.json"
    new_folder = not os.path.lexists(folder)
    before = journal.snapshot(path)
    # What the helper writes (operator_language.write, into a file of mkstemp), never read back from the disk. Should the
    # helper write otherwise, the rollback keeps the file and the message says that the state is not known.
    body = (json.dumps({"version": 1, "language": language}, indent=2) + "\n").encode("utf-8")
    written = False
    try:
        helper.preference(root, language)
        written = True
    finally:  # the helper may fail after it created the folder; the folder is noted first, so it is taken back last
        if new_folder and folder.is_dir():
            changes.note(folder, None, journal.DIRECTORY)
        if written:
            changes.note(path, before, journal.file(0o600 & ~fsafe.current_umask(), body))


def language_only(ctx, target, requested_language):
    """Save the operator language (no plugin.json, Git or origin needed): ignore rule first, then helper."""
    root, name, state = detection.detect_target(ctx, target, allow_unconfigured=True)
    plan = inspection.inspect(
        ctx, root, requested_language
    )  # every technical conflict is detected before the first write
    language, preference, ignore_text = plan["language"], plan["preference"], plan["ignore_text"]
    created_dirs, saved = [], False
    ignore = {"rule_present": has_rule(ignore_text), "changed": False}
    project_existed = os.path.lexists(root / ".project")
    changes = journal.Journal()
    try:
        if not has_rule(ignore_text):
            ignore = add_ignore_rule(root, changes)
        if preference["operator_language"] is None:
            save_language(language, root, requested_language, changes)
            saved = True
    except (OSError, ValueError) as exc:  # a coded failure is a ValueError
        raise failure_of(exc, changes.rollback()) from exc
    if not project_existed and os.path.isdir(root / ".project"):
        created_dirs.append(".project")
    stored = preference["operator_language"] or (requested_language if saved else None)
    return {
        "operation": "language",
        "ok": True,
        "state": state,
        "target": str(root),
        "plugin": name,
        "language": {"operator_language": stored, "needs_choice": stored is None, "saved": saved},
        "gitignore": ignore,
        "created": {"files": [], "directories": created_dirs},
        "next": "status",
        "target_code_executed": False,
    }


def change_language(ctx, target, requested_language):
    """R9: the explicit change of the saved operator language of this project. The preference must exist already; only
    `.project/operator.json` is written, and an identical language writes nothing. Content languages stay untouched."""
    root, name, state = detection.detect_target(ctx, target, allow_unconfigured=True)
    plan = inspection.inspect(
        ctx, root, None
    )  # every technical conflict is detected before the write
    helper, previous = plan["language"], plan["preference"]["operator_language"]
    try:
        helper.validate_language(requested_language)
    except ValueError as exc:
        raise from_language_helper(exc) from exc
    if previous is None:
        raise failure(
            "language_not_saved",
            root / ".project/operator.json",
            "No operator language is saved yet; setup asks for it first",
        )
    changed = previous != requested_language
    if changed:
        changes = journal.Journal()
        try:
            save_language(helper, root, requested_language, changes)
        except (OSError, ValueError) as exc:  # a coded failure is a ValueError
            raise failure_of(exc, changes.rollback()) from exc
    words = ctx.shared.texts.section("language_change", messages.pick(requested_language))
    return {
        "operation": "change-language",
        "ok": True,
        "state": state,
        "target": str(root),
        "plugin": name,
        "changed": changed,
        "language": {
            "operator_language": requested_language,
            "previous": previous,
            "needs_choice": False,
        },
        "result_message": words["changed" if changed else "unchanged"].format(
            language=requested_language, previous=previous
        ),
        "next": "status",
        "target_code_executed": False,
    }

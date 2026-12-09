"""Status and gate answers: dispatch priority and the report structure."""

import os

from runtime_context import Failure

from . import associations, detection, evidence_files, inspection, messages, preferences
from .constants import IGNORE_RULES
from .context import Context


def next_flow(operation, needs_choice, plan, missing, state):
    """Fixed priority (R17): conflict/error stops; then language, configuration, skeleton, sync decisions, ready.
    Flow operations (setup) only say to run status again; status decides."""
    if operation != "status":
        return "status"
    if needs_choice:
        return "language"
    if state == "unconfigured":
        return "configure"
    removals = plan["removals"]
    if (
        missing
        or plan["pending"]
        or plan["updates"]
        or plan["rule_pending"]
        or removals["auto"]
        or removals["lock_cleanup"]
    ):
        return "skeleton"
    if plan["decisions"] or removals["decisions"]:
        return "sync"
    return "ready"


def pending_writes(plan):
    """What the skeleton flow is about to write to the project; its own evidence file is bookkeeping and never part of it."""
    entries = [(path, "create") for path, state in plan["files"].items() if state == "missing"]
    entries += [(path, "change") for path in plan["updates"]]
    entries += [(path, "delete") for path in plan["removals"]["auto"]]
    if plan["rule_pending"]:
        entries.append((".gitignore", "create" if plan["ignore_text"] is None else "change"))
    return entries


def written(ctx, root, plan, created_files, updated_files, removed_files, ignore):
    """The list of what the skeleton flow wrote to the project; the evidence file is never listed."""
    created, updated = list(created_files), list(updated_files)
    if ignore and ignore.get("changed"):
        (created if plan["ignore_text"] is None else updated).append(".gitignore")
    return messages.write_result(
        updated, created, removed_files, messages.language_for(root), context=ctx.shared
    )


def report(
    ctx,
    operation,
    root,
    name,
    plan,
    created_files=(),
    created_dirs=(),
    lock_changed=False,
    ignore=None,
    saved=False,
    unverified=(),
    state="plugin",
    removed_files=(),
    removed_dirs=(),
    updated_files=(),
):
    files = plan["files"]
    preference = plan["preference"]
    different = sorted(r for r, s in files.items() if s in ("accepted", "decision_needed"))
    missing = sorted(r for r, s in files.items() if s == "missing")
    directories = list(plan["directories"])
    words = ctx.shared.texts.section("status", messages.pick(messages.language_for(root)))
    if (
        ".project" not in directories
        and not os.path.isdir(root / ".project")
        and (plan["pending"] or preference["needs_choice"])
    ):
        directories.append(".project")  # management folder needed for language and/or lock
    following = next_flow(operation, preference["needs_choice"], plan, missing, state)
    asks = operation == "status" and following == "skeleton"
    return {
        "operation": operation,
        "ok": True,
        "state": state,
        "target": str(root),
        "plugin": name,
        "plugin_configured": state != "unconfigured",
        "configuration": {
            "plugin": ctx.plugin,
            "configured": state != "unconfigured",
            "kind": state if state in ctx.kinds else None,
        },
        "next": following,
        "write_request": messages.write_request(
            pending_writes(plan), messages.language_for(root), context=ctx.shared
        )
        if asks
        else None,
        "write_declined": messages.write_declined(messages.language_for(root), context=ctx.shared)
        if asks
        else None,
        "result_message": written(
            ctx, root, plan, created_files, updated_files, removed_files, ignore
        )
        if operation == "setup"
        else None,
        "updated": list(updated_files),
        "outdated": list(plan["updates"]),
        "skeleton": {
            "open": bool(
                missing
                or plan["pending"]
                or plan["updates"]
                or plan["rule_pending"]
                or plan["removals"]["auto"]
                or plan["removals"]["lock_cleanup"]
            )
            if operation == "status"
            else False,
            "missing_files": missing,
            "lock_pending": list(plan["pending"]) if operation == "status" else [],
            "ignore_rule_pending": plan["rule_pending"] if operation == "status" else False,
            "different": different,
            "accepted_deviations": sorted(r for r, s in files.items() if s == "accepted"),
        },
        "sync": {
            "needed": bool(plan["decisions"] or plan["removals"]["decisions"])
            if operation == "status"
            else False,
            "decisions": list(plan["decisions"]) if operation == "status" else [],
        },
        "kept": list(plan.get("kept", [])) if operation == "status" else [],
        "removals": {
            "auto": list(plan["removals"]["auto"]),
            "decisions": list(plan["removals"]["decisions"]),
            "kept": list(plan["removals"]["kept"]),
            "unowned": list(plan["removals"]["unowned"]),
            "lock_cleanup": list(plan["removals"]["lock_cleanup"]),
        }
        if operation == "status"
        else {"auto": [], "decisions": [], "kept": [], "unowned": [], "lock_cleanup": []},
        "removed": {"files": list(removed_files), "directories": list(removed_dirs)},
        "conflicts": [],
        "files": dict(files),
        "missing": {
            "files": missing,
            "directories": [d for d in directories if not os.path.isdir(root / d)],
        },
        "identical": sorted(r for r, s in files.items() if s == "identical"),
        "different": different,
        "created": {
            "files": list(created_files),
            "directories": list(created_dirs),
            "unverified": list(unverified),
        },
        "language": {
            "operator_language": preference["operator_language"],
            "needs_choice": preference["needs_choice"],
            "saved": saved,
        },
        "gitignore": ignore
        or {"rule_present": preferences.has_rule(plan["ignore_text"]), "changed": False},
        "lock": {
            "path": ctx.lock_path,
            "exists": plan["lock_exists"] or lock_changed,
            "changed": lock_changed,
            "pending": [] if operation == "setup" else list(plan["pending"]),
        },
        "matches_template": state != "unconfigured"
        and all(s in ("identical", "removed") for s in files.values()),
        "target_code_executed": False,
        "limitations": [words["update"], words["ignore"].format(rules=", ".join(IGNORE_RULES))],
    }


def status(ctx, target):
    root, name, state = detection.detect_target(ctx, target, allow_unconfigured=True)
    plan = inspection.inspect(ctx, root, None)
    plan["kept"] = inspection.kept_files(ctx, root, plan)
    evidence = evidence_files.read_evidence(ctx, root) if state != "unconfigured" else None
    return dict(
        report(ctx, "status", root, name, plan, state=state),
        entries=sorted(os.listdir(root)),
        association=associations.association_report(ctx, root, evidence),
    )


def conflict_result(shared, target, failure, language=None):
    """A read that finds a conflict answers with the state `conflict` and the finished message in the layout of every failure
    (a result with exit 1, not a failure: the person is told what to fix, nothing was written)."""
    return {
        "operation": "status",
        "ok": False,
        "state": "conflict",
        "next": "stop",
        "target": str(target),
        "conflicts": [
            {
                "path": failure.facts.get("path", "."),
                "reason": failure.facts.get("detail", ""),
                "code": failure.code,
            }
        ],
        "message": messages.render(
            "setup",
            failure.code,
            failure.facts,
            messages.language_for(target, language),
            changed="none",
            context=shared,
        ),
        "created": {"files": [], "directories": []},
        "target_code_executed": False,
    }


def read_status(shared, plugin, target, language=None):
    """`status` as an answer: a conflict, also a technical one while reading (the parent data included), is the answer
    `conflict_result` (R26)."""
    try:
        return status(Context(shared, plugin), target)
    except (Failure, OSError) as exc:
        return conflict_result(
            shared,
            target,
            exc if isinstance(exc, Failure) else Failure("UNKNOWN", detail=str(exc)),
            language,
        )


def gate(ctx, target, action, language=None):
    """Write-free answer to: may a writing skill other than setup (docs, modify) start? Open means the
    state is not ready; the caller stops and points to the setup call of the running plugin. Never writes and runs no flow.
    The stop message comes from messages.py, in `language` (else the saved operator language, else English)."""
    lang = messages.language_for(target, language)
    try:
        data = status(ctx, target)
    except (Failure, OSError) as exc:
        reason = messages.gate_reason("stop", "en", context=ctx.shared)
        return {
            "operation": "gate",
            "ok": False,
            "ready": False,
            "next": "stop",
            "target": str(target),
            "reason": reason,
            "detail": str(exc.facts.get("detail", "") if isinstance(exc, Failure) else exc),
            "run": "/" + ctx.plugin + ":setup (in Codex: $" + ctx.plugin + ":setup)",
            "message": messages.gate_message(action, "stop", lang, context=ctx.shared),
            "target_code_executed": False,
        }
    ready = bool(data["ok"]) and data["next"] == "ready"
    reason = "" if ready else messages.gate_reason(data["next"], "en", context=ctx.shared)
    detail = "; ".join(str(c.get("reason", "")) for c in data["conflicts"]) or None
    return {
        "operation": "gate",
        "ok": ready,
        "ready": ready,
        "next": data["next"],
        "target": data["target"],
        "reason": reason,
        "detail": detail,
        "run": None if ready else "/" + ctx.plugin + ":setup (in Codex: $" + ctx.plugin + ":setup)",
        "message": None
        if ready
        else messages.gate_message(action, data["next"], lang, context=ctx.shared),
        "target_code_executed": False,
    }

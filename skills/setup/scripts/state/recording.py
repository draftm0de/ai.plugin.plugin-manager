"""Writes the configuration evidence after a passed configuration run."""

import json
from datetime import datetime, timezone

from . import associations, detection, fsafe, journal, skeleton
from .constants import EVIDENCE_PATH, EVIDENCE_VERSION, NAME, failure, failure_of


def record(ctx, target, kind, artifact):
    """Write the configuration evidence after a successful configuration run (never earlier)."""
    root, name, state = detection.detect_target(ctx, target)
    if kind not in ctx.kinds or not NAME.fullmatch(artifact or ""):
        raise failure("ARGS_INVALID", detail="kind must be a known kind and artifact a valid name")
    product_file = ctx.kinds[kind]["product"]
    if product_file and detection.product_name(root, product_file) != artifact:
        raise failure(
            "identity_differs",
            root,
            "The root product file " + product_file + " must exist and carry the name " + artifact,
        )
    if state != "unconfigured" and (state, name) != (kind, artifact):
        raise failure(
            "already_configured",
            root / EVIDENCE_PATH.format(plugin=ctx.plugin),
            "The workpackage is already configured differently",
        )
    identity = None
    if state == "unconfigured" and ctx.kinds[kind]["requires_marketplace"]:
        association, _, found = associations.resolve_association(ctx, root, artifact)
        if association != "ok":
            raise failure(
                "not_associated",
                detail="A plugin belongs to exactly one marketplace whose catalog lists it (association state: "
                + association
                + "); nothing was written",
            )
        identity = found
    created_dirs, created_files = [], []
    path = EVIDENCE_PATH.format(plugin=ctx.plugin)
    if state == "unconfigured":
        body = (
            json.dumps(
                {
                    "schema_version": EVIDENCE_VERSION,
                    "plugin": ctx.plugin,
                    "kind": kind,
                    "artifact": artifact,
                    "configured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "marketplace": identity,
                },
                indent=2,
            )
            + "\n"
        ).encode()
        changes = journal.Journal()
        try:
            skeleton.ensure_plugin_dir(ctx, root, created_dirs, changes)
            if not fsafe.replace_if_unchanged(
                root / path, body, 0o666 & ~fsafe.current_umask(), None
            ):
                raise failure(
                    "changed_meanwhile",
                    root / path,
                    "Evidence appeared meanwhile; nothing was overwritten",
                )
            created_files.append(path)
        except (OSError, ValueError) as exc:  # a coded failure is a ValueError
            raise failure_of(exc, changes.rollback()) from exc
    return {
        "operation": "record",
        "ok": True,
        "state": kind,
        "target": str(root),
        "plugin": artifact,
        "created": {
            "files": created_files,
            "directories": [str(d.relative_to(root)) for d in created_dirs],
        },
        "next": "status",
        "target_code_executed": False,
    }

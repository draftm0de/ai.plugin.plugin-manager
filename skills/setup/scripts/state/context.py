"""The setup layer over the shared context of one helper call: the plugin that owns the evidence, its kinds and the active skeleton.

Nothing here is module-global and nothing has a default: every function that needs it receives it as its first parameter
`ctx`, built from the shared context (runtime_context.py), which the entry file resolved once."""

import os

from . import fsafe
from .constants import HASH_HINT, MANIFEST_KEYS, NAME, SHA256, SKELETON_PATH, SYNC_KEYS, failure


class Context:
    """shared: the shared context (data of the parent, the Manager itself that is never a target, texts);
    plugin: the running plugin that owns the evidence; kinds: read from the data; the active skeleton follows the
    kind that detect_target finds (use_kind)."""

    def __init__(self, shared, plugin):
        if not isinstance(plugin, str) or not NAME.fullmatch(plugin):
            raise failure(
                "ARGS_INVALID", detail="The running plugin needs a valid name (plugin.json)"
            )
        self.shared = shared
        self.plugin = plugin
        self.lock_path = SKELETON_PATH.format(plugin=plugin)
        self.source_root = shared.data
        self.manager_root = shared.manager_root
        self.kinds = read_kinds(self.source_root)
        self.use_kind(None)

    def use_kind(self, kind):
        """Select the skeleton of a configured kind; None (unconfigured) has no skeleton at all."""
        if kind is None:
            self.template_base, self.managed_files, self.sync_file = None, (), {}
        else:
            self.template_base, self.managed_files, self.sync_file = (
                self.kinds[kind]["base"],
                self.kinds[kind]["common"],
                self.kinds[kind]["files"],
            )


def safe_relative(value):
    return (
        isinstance(value, str)
        and value != ""
        and not value.startswith("/")
        and "\\" not in value
        and all(part not in ("", ".", "..") for part in value.split("/"))
    )


def read_kinds(source_root):
    """Read the kinds from skills/_shared/manifests/<kind>.json (product, derived) and the generated
    <kind>.sync.json (files with hash and executable bit, removed tombstones); the sources of the synced
    files live in skills/_shared/templates/<kind>/sync/."""
    kinds = {}
    base = source_root / "manifests"
    if fsafe.check_chain(source_root, "manifests", "dir") == "missing":
        raise failure("template_base", detail="Template base is missing: " + str(base))
    for filename in sorted(os.listdir(base)):
        name = filename[:-5]
        if not filename.endswith(".json") or not NAME.fullmatch(
            name
        ):  # <kind>.sync.json has a dot: never a kind
            continue
        relative = "manifests/" + filename
        data = read_template_json(source_root, relative)
        derived_ok = (
            isinstance(data, dict)
            and isinstance(data.get("derived"), list)
            and all(
                isinstance(d, dict)
                and set(d) == {"path", "generate", "check"}
                and safe_relative(d["path"])
                and isinstance(d["generate"], str)
                and isinstance(d["check"], str)
                for d in data["derived"]
            )
        )
        if not (
            isinstance(data, dict)
            and set(data) == MANIFEST_KEYS
            and type(data["schema_version"]) is int
            and data["schema_version"] == 1
            and derived_ok
            and type(data["requires_marketplace"]) is bool
            and (data["product"] is None or safe_relative(data["product"]))
        ):
            raise failure(
                "template_base",
                detail="Unsupported kind manifest "
                + relative
                + " (schema_version 1 with product, requires_marketplace, derived); no migration",
            )
        sync_relative = "manifests/" + name + ".sync.json"
        sync = read_template_json(source_root, sync_relative)
        files_ok = (
            isinstance(sync, dict)
            and set(sync) == SYNC_KEYS
            and type(sync["schema_version"]) is int
            and sync["schema_version"] == 1
            and isinstance(sync["files"], dict)
            and isinstance(sync["removed"], list)
            and all(
                safe_relative(k)
                and isinstance(v, dict)
                and set(v) == {"sha256", "executable"}
                and isinstance(v["sha256"], str)
                and SHA256.fullmatch(v["sha256"])
                and type(v["executable"]) is bool
                for k, v in sync["files"].items()
            )
            and all(safe_relative(v) for v in sync["removed"])
            and len(set(sync["removed"])) == len(sync["removed"])
        )
        if not files_ok:
            raise failure(
                "template_base",
                detail="Unsupported or invalid sync file "
                + sync_relative
                + " (schema_version 1 with files and removed)"
                + HASH_HINT,
            )
        if set(sync["files"]) & set(sync["removed"]):
            raise failure(
                "template_base",
                detail="A path is listed as synced file and as removed: "
                + ", ".join(sorted(set(sync["files"]) & set(sync["removed"])))
                + HASH_HINT,
            )
        kinds[name] = {
            "base": "templates/" + name + "/sync",
            "product": data["product"],
            "requires_marketplace": data["requires_marketplace"],
            "files": {k: dict(v) for k, v in sync["files"].items()},
            "removed": tuple(sync["removed"]),
            "common": tuple(sorted(sync["files"])) + tuple(sync["removed"]),
            "derived": tuple(data["derived"]),
        }
    if not kinds:
        raise failure("template_base", detail="No kind manifest found under manifests/")
    return kinds


def read_template_json(source_root, relative):
    try:
        fsafe.check_chain(source_root, relative, "file")
        return fsafe.strict_json((source_root / relative).read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError, OSError) as exc:  # a coded failure is a ValueError
        raise failure(
            "template_base",
            detail="Invalid kind file "
            + relative
            + ": "
            + str(getattr(exc, "facts", {}).get("detail", exc))
            + HASH_HINT,
        ) from exc

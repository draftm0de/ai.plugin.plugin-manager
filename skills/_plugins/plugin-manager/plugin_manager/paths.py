"""Locate and validate one plugin without inspecting optional resources."""

import json
import sys
from dataclasses import dataclass
from decimal import Decimal
from importlib.machinery import PathFinder
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

MANIFESTS = ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json")
BUNDLE = Path("skills/_plugins/plugin-manager")


def _read(path, code, **options):
    try:
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(code)
        data = json.loads(path.read_text(encoding="utf-8"), **options)
    except (OSError, ValueError, RuntimeError) as exc:
        raise ValueError(code, path) from exc
    if not isinstance(data, dict):
        raise ValueError(code, path)
    return data


def _reject_constant(token):
    raise ValueError(token)


def _check_bundle(bundle):
    marker = bundle / "bundle.json"
    # Only integer tokens become Decimal, avoiding int's digit limit on ignored fields.
    data = _read(marker, "invalid_bundle", parse_constant=_reject_constant, parse_int=Decimal)
    schema = data.get("schema")
    if not isinstance(schema, Decimal) or schema != 1 or data.get("name") != "plugin-manager":
        raise ValueError("invalid_bundle", marker)


def _manifest(root):
    for relative in MANIFESTS:
        path = root / relative
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        return path
    return None


@dataclass(frozen=True, slots=True)
class Paths:
    plugin_root: Path
    bundle_root: Path
    manifest: Path
    skills: Path
    shared: Path
    messages: Path
    provisioning: Path

    @classmethod
    def resolve(cls, entry_file):
        return discover(entry_file)[0]


def discover(entry_file):
    """Stop at the first manifest. The entry and the imported package must agree."""
    entry = Path(entry_file).resolve(strict=True)
    package = Path(__file__).absolute()
    for root in entry.parents:
        manifest = _manifest(root)
        if manifest is not None:
            if package != root / BUNDLE / "plugin_manager/paths.py" or package.resolve() != package:
                raise ValueError("foreign_bundle", root)
            return _load(root, manifest)
    raise ValueError("missing_manifest", entry)


def from_root(plugin_root):
    root = Path(plugin_root).resolve(strict=True)
    manifest = _manifest(root)
    if manifest is None:
        raise ValueError("missing_manifest", root)
    return _load(root, manifest)


def _load(root, manifest):
    name = _read(manifest, "invalid_manifest").get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("invalid_manifest", manifest)
    skills = root / "skills"
    if not skills.is_dir():
        raise ValueError("missing_skills", skills)
    bundle = root / BUNDLE
    _check_bundle(bundle)
    shared = skills / "_shared"
    return Paths(
        root, bundle, manifest, skills, shared, shared / "messages", skills / "_provisioning"
    ), name


def renderer():
    """Share the local legacy class unless another package owns its import name."""
    path = Path(__file__).absolute().parents[1] / "messages/base.py"
    if not path.is_file() or path.resolve() != path:
        raise ImportError("invalid_renderer")
    package = sys.modules.get("messages")
    locations = getattr(package, "__path__", None)
    if package is None:
        spec = PathFinder.find_spec("messages")
        locations = spec.submodule_search_locations if spec else None
    local = PathFinder.find_spec("messages.base", locations) if locations else None
    if local and local.origin == str(path):
        from messages import base

        return base
    spec = spec_from_file_location("plugin_manager._renderer", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

"""Explicit creation-time licensing; never infer rights holders or legal terms."""

import re
from pathlib import Path


def failure(code, **facts):
    """A failure with a message code (see the generator's own `failure`); imported late, the generator imports this module."""
    from repo import failure as coded

    return coded(code, **facts)


def plan(root, license_id, license_file, copyright_year, copyright_holder, *, ctx):
    if not isinstance(license_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9.+-]*", license_id
    ):
        raise failure(
            "license_missing",
            detail="Explicit --license identifier or --license deferred is required",
        )
    existing = [
        root / name
        for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")
        if (root / name).exists() or (root / name).is_symlink()
    ]
    if license_id == "deferred":
        if existing or license_file or copyright_year or copyright_holder:
            raise failure(
                "license_conflict",
                detail="Deferred license conflicts with existing license or supplied licensing inputs",
                path=root,
            )
        return {"status": "deferred", "identifier": None, "file": None, "content": None}
    if license_file:
        path = Path(license_file).absolute()
        if any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file():
            raise failure(
                "license_file_unusable",
                detail="License source must be an explicit regular file without symlinks",
            )
        if any(
            p in {".git", ".local", ".aws", ".ssh", "node_modules", ".venv"}
            or p.startswith(".env")
            for p in path.parts
        ) or path.suffix in {".pem", ".key"}:
            raise failure(
                "license_file_unusable",
                detail="Private or generated paths are not license sources",
            )
        if copyright_year or copyright_holder:
            raise failure(
                "license_file_unusable",
                detail="Complete license file and template copyright inputs are mutually exclusive",
            )
        try:
            content = path.read_bytes()
            text = content.decode("utf-8")
        except (
            OSError,
            UnicodeDecodeError,
        ):  # unreadable or not UTF-8 text: unusable, before any write
            raise failure(
                "license_file_unusable",
                detail="License source must be a readable UTF-8 text file",
            ) from None
        if not text.strip() or re.search(
            r"\{\{.*?\}\}|<YEAR>|<COPYRIGHT HOLDER>|\[year\]|\[fullname\]",
            text,
            re.IGNORECASE,
        ):
            raise failure(
                "license_file_unusable",
                detail="License source must contain complete confirmed text without placeholders",
            )
    elif license_id == "MIT":
        if not isinstance(copyright_year, str) or not re.fullmatch(
            r"\d{4}(?:-\d{4})?", copyright_year
        ):
            raise failure(
                "copyright_missing",
                detail="MIT requires confirmed --copyright-year (YYYY or YYYY-YYYY)",
            )
        if (
            not isinstance(copyright_holder, str)
            or not copyright_holder.strip()
            or any(ord(c) < 32 for c in copyright_holder)
            or any(c in copyright_holder for c in "{}<>")
        ):
            raise failure(
                "copyright_missing",
                detail="MIT requires a confirmed single-line --copyright-holder",
            )
        content = (
            (ctx.templates / "licenses" / "MIT.txt")
            .read_text()
            .replace("{{YEAR}}", copyright_year)
            .replace("{{HOLDER}}", copyright_holder)
            .encode()
        )
    else:
        raise failure(
            "license_no_template",
            detail="Unsupported license template; supply a confirmed complete --license-file with --license",
        )
    if len(existing) > 1:
        raise failure(
            "license_conflict",
            detail="Multiple existing license files require explicit review before creation",
            path=root,
        )
    for path in existing:
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise failure(
                "license_conflict",
                detail="Existing license differs; preserve it and resolve the conflict before creation",
                path=root,
            )
    return {
        "status": "implemented",
        "identifier": license_id,
        "file": existing[0].name if existing else "LICENSE",
        "content": content,
    }


def record(decision, *, ctx):
    """The text of license.md for a decision, from its template."""
    name = "record.md" if decision["identifier"] else "record-deferred.md"
    text = (ctx.templates / "licenses" / name).read_text(encoding="utf-8")
    return text.replace("{{IDENTIFIER}}", decision["identifier"] or "").replace(
        "{{FILE}}", decision["file"] or ""
    )


def document(stage, decision, *, ctx):
    """Persist the decision once in license.md of the documentation; no start page gets a license line."""
    from verify.docs import DOCS

    (stage / DOCS / "license.md").write_text(
        record(decision, ctx=ctx), encoding="utf-8"
    )


def check(root, decision, language=None, *, ctx):
    import json

    from verify.docs import DOCS

    words = ctx.texts.section("licensing", language or "en")
    errors = []
    for name in ("plugin.json", ".claude-plugin/plugin.json"):
        if (
            json.loads((root / name).read_text()).get("license")
            != decision["identifier"]
        ):
            errors.append(words["metadata_differs"].format(file=name))
    if decision["file"]:
        target = root / decision["file"]
        if (
            not target.is_file()
            or target.is_symlink()
            or target.read_bytes() != decision["content"]
        ):
            errors.append(words["file_changed"])
    elif any(
        (root / name).exists() for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")
    ):
        errors.append(words["deferred_conflict"])
    page = root / DOCS / "license.md"
    if not page.is_file() or page.is_symlink():
        errors.append(words["decision_missing"])
    else:
        text = page.read_text(encoding="utf-8")
        expected = (
            record(decision, ctx=ctx).split("\n\n")[1].strip()
        )  # the paragraph that states the decision
        if expected not in text:
            errors.append(words["decision_differs"])
    return {
        "status": decision["status"],
        "identifier": decision["identifier"],
        "file": decision["file"],
        "valid": not errors,
        "errors": errors,
    }


def license_plugin(
    root,
    license,
    license_file,
    copyright_year,
    copyright_holder,
    message_language=None,
    *,
    ctx,
):
    """Give a plugin that exists without a license the chosen one (R6): the license file, the identifier in its
    manifests and, when missing, the record license.md of the documentation. A license that is there is never replaced."""
    import repo
    from verify.docs import DOCS

    root = repo.safe_path(root)
    if root.resolve() == ctx.plugin_root:
        raise repo.failure("manager_target", path=root)
    manifest = repo.safe_path(root / "plugin.json")
    if not manifest.is_file():
        raise repo.failure("no_plugin_repository", path=root)
    decision = plan(
        root, license, license_file, copyright_year, copyright_holder, ctx=ctx
    )
    if not decision[
        "identifier"
    ]:  # a deferred decision writes nothing: there is nothing to call
        raise repo.failure("license_missing")
    files = {root / decision["file"]: decision["content"]}
    for path in (
        manifest,
        root / ".claude-plugin/plugin.json",
        root / ".codex-plugin/plugin.json",
    ):
        if not repo.safe_path(path).is_file():
            continue
        data = repo.read(path)
        if data.get("license") not in (None, decision["identifier"]):
            raise repo.failure("license_conflict", path=path)
        if "license" not in data:
            files[path] = repo.encode(dict(data, license=decision["identifier"]))
    replace = set(files) - {root / decision["file"]}
    page = repo.safe_path(root / DOCS / "license.md")
    if not page.exists():
        files[page] = record(decision, ctx=ctx).encode("utf-8")
    changed = repo.apply(files, replace)
    language = repo.language_for(root, message_language)
    return {
        "action": "license",
        "license": decision["identifier"],
        "changed": changed,
        "published": False,
        "result_message": repo.written(
            root, changed, {str(path) for path in replace}, language, ctx=ctx
        ),
    }

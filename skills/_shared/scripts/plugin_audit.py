#!/usr/bin/env python3
"""Read-only plugin structure audit and internal `create --kind plugin` builder."""

import importlib.util
import json
import re
import sys
from pathlib import Path


def failure(code, **facts):
    """A failure with a message code (see the generator's own `failure`); imported late, the generator imports this module."""
    from workflows import failure as coded

    return coded(code, **facts)


class Described(ValueError):
    """A content problem whose message is already the finished wording from the texts."""


UNSAFE = {".local", ".env", ".git", ".tmp", ".DS_Store", "__pycache__", "node_modules", "dist"}


def candidates(root):
    result = {}
    for folder in ("skills", ".claude/skills", ".agents/skills"):
        for path in sorted((root / folder).glob("*/SKILL.md")):
            result.setdefault(path.parent.name, set()).add(path.parent.resolve())
    return result


def audit(root, *, ctx, language=None):
    from documentation import validate
    from repository_policy import hygiene, python_payload

    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise failure("folder_missing", detail="Plugin repository directory not found", path=root)
    checks = []
    words = ctx.texts.section("audit", language)
    call = {"plugin": ctx.plugin}

    def add(code, status, message):
        checks.append({"id": code, "status": status, "message": message})

    manifests = []
    for relative in ("plugin.json", ".claude-plugin/plugin.json"):
        path = root / relative
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if (
                    not isinstance(data, dict)
                    or not isinstance(data.get("name"), str)
                    or not data["name"]
                    or not isinstance(data.get("description"), str)
                    or not data["description"]
                ):
                    raise Described(words["manifest_fields"])  # caught here
                if "version" in data and not isinstance(data["version"], str):
                    raise Described(words["manifest_version"])  # caught here
                manifests.append(data)
                add(relative, "pass", words["manifest_ok"])
            except Described as exc:
                add(relative, "fail", str(exc))
            except (ValueError, OSError):
                add(relative, "fail", words["manifest_unreadable"].format(path=relative))
    if not manifests:
        add("plugin_manifest", "fail", words["manifest_none"])
    else:
        names = {value["name"] for value in manifests}
        versions = {value.get("version") for value in manifests if value.get("version")}
        add("identity", "pass" if len(names) == 1 else "fail", words["identity"])
        add("version", "pass" if not versions else "fail", words["version"])
    # Inspect legacy layouts, but never certify them as the common source layout.
    layout_issues = []
    portable = root / "plugin.json"
    if portable.is_file():
        try:
            extensions = json.loads(portable.read_text(encoding="utf-8")).get("extensions", {})
            layout_issues.extend(
                words["layout_key"].format(key=key)
                for key in sorted(extensions)
                if key.endswith(".distribution") and key != "io.draftmode.distribution"
            )
            config = extensions.get("io.draftmode.distribution", {})
            if config.get("skillRoot", "skills") != "skills":
                layout_issues.append(words["layout_root"])
        except (ValueError, AttributeError):
            layout_issues.append(words["layout_unresolved"])
    else:
        layout_issues.append(words["layout_manifest"])
    for folder in (".claude/skills", ".agents/skills"):
        if (root / folder).exists():
            layout_issues.append(words["layout_local"].format(folder=folder))
    add(
        "neutral_source_layout",
        "fail" if layout_issues else "pass",
        "; ".join(layout_issues) if layout_issues else words["layout_ok"],
    )
    skills = candidates(root)
    add("skills", "pass" if skills else "fail", words["skills"])
    duplicates = [name for name, paths in skills.items() if len(paths) > 1]
    add(
        "source_of_truth",
        "fail" if duplicates else "pass",
        words["truth_fail"].format(names=", ".join(duplicates))
        if duplicates
        else words["truth_ok"],
    )
    for name, paths in skills.items():
        for path in paths:
            text = (path / "SKILL.md").read_text(encoding="utf-8")
            front = text.split("---", 2)
            valid = (
                text.startswith("---\n")
                and len(front) == 3
                and re.search(r"^name:\s*\S", front[1], re.MULTILINE)
                and re.search(r"^description:\s*\S", front[1], re.MULTILINE)
            )
            add("skill:" + name, "pass" if valid else "fail", words["skill_front"])
            suspicious = []
            for item in path.rglob("*"):
                if (
                    item.is_symlink()
                    or item.name in (UNSAFE - {"__pycache__"})
                    or item.name.startswith(".env.")
                    or item.suffix in (".pem", ".key")
                ):
                    suspicious.append(str(item.relative_to(path)))
            add(
                "payload:" + name,
                "fail" if suspicious else "pass",
                words["payload_fail"].format(paths=", ".join(suspicious))
                if suspicious
                else words["payload_ok"],
            )
    # Load our trusted template, never the target repository's executable code.
    templates = ctx.templates
    template = templates / "plugin/sync"
    for relative in ("scripts/plugin.py",):
        target = root / relative
        matches = (
            target.is_file()
            and not target.is_symlink()
            and target.read_bytes() == (template / relative).read_bytes()
        )
        add(
            "installer:" + relative,
            "pass" if matches else "fail",
            words["installer_ok"] if matches else words["installer_fix"],
        )
    # The standards are managed by the plugin manager and identical in every plugin (R27); SCOPE.md holds only the plugin's goal.
    standard_files = sorted((template / "docs/standards").glob("*.md"))
    for source in standard_files:
        target = root / "docs/standards" / source.name
        same = (
            target.is_file()
            and not target.is_symlink()
            and target.read_bytes() == source.read_bytes()
        )
        add(
            "standards:" + source.name,
            "pass" if same else "fail",
            words["standard_ok"] if same else words["standard_fix"].format(**call),
        )
    agents, managed_agents = root / "AGENTS.md", template / "AGENTS.md"
    same = (
        agents.is_file()
        and not agents.is_symlink()
        and agents.read_bytes() == managed_agents.read_bytes()
    )
    add(
        "standards:AGENTS.md",
        "pass" if same else "fail",
        words["agents_ok"] if same else words["agents_fix"].format(**call),
    )
    own = {
        name: (root / name).read_text(encoding="utf-8")
        for name in ("SCOPE.md", "CUSTOM.AGENTS.md")
        if (root / name).is_file() and not (root / name).is_symlink()
    }
    copied = sorted(
        {
            name + ": " + line.strip()
            for source in standard_files
            for line in source.read_text(encoding="utf-8").splitlines()
            if len(line.strip()) >= 60
            for name, text in own.items()
            if line.strip() in text
        }
    )
    add(
        "standards:scope",
        "fail" if copied else "pass",
        words["scope_copy"].format(line=copied[0][:80])
        if copied
        else words["scope_ok"].format(**call),
    )
    makefile, managed = root / "Makefile", template / "Makefile"
    same_make = (
        makefile.is_file()
        and not makefile.is_symlink()
        and makefile.read_bytes() == managed.read_bytes()
    )
    add(
        "installer:make",
        "pass" if same_make else "fail",
        words["make_ok"] if same_make else words["make_fix"].format(**call),
    )
    try:
        spec = importlib.util.spec_from_file_location(
            "trusted_plugin_template", template / "scripts/plugin.py"
        )
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        engine.ROOT = root
        engine.repository_metadata(check=True)
        spec = importlib.util.spec_from_file_location(
            "trusted_payload_template", templates / "marketplace/sync/scripts/plugin_payload.py"
        )
        packaging = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packaging)
        packaging.ROOT = root
        _, portable, _ = packaging.payload()  # In-memory only; never execute target code.
        py_errors, py_warnings = python_payload(portable, words)
        add(
            "python_payload",
            "fail" if py_errors else ("warning" if py_warnings else "pass"),
            "; ".join(py_errors + py_warnings) if py_errors or py_warnings else words["python_ok"],
        )
        add("installer:manifest", "pass", words["manifest_resolves"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        add("installer:manifest", "fail", words["installer_manifest_fail"])
    for label, present, message in (
        (
            "development",
            (root / "Makefile").is_file() and (root / "scripts").is_dir(),
            words["present_development"],
        ),
        ("tests", any((root / "tests").rglob("test_*.py")), words["present_tests"]),
        ("ci", any((root / ".github/workflows").glob("*.yml")), words["present_ci"]),
        (
            "license",
            any((root / name).is_file() for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")),
            words["present_license"],
        ),
    ):
        add(label, "pass" if present else "warning", message)
    hygiene_errors, hygiene_warnings = hygiene(root, words)
    add(
        "repository_hygiene",
        "fail" if hygiene_errors else ("warning" if hygiene_warnings else "pass"),
        "; ".join(hygiene_errors + hygiene_warnings)
        if hygiene_errors or hygiene_warnings
        else words["hygiene_ok"],
    )
    try:
        errors = validate(root, language or "en", texts=ctx.texts)
        add(
            "documentation",
            "warning" if errors else "pass",
            "; ".join(errors) if errors else words["documentation_ok"],
        )
    except (OSError, ValueError):
        add("documentation", "warning", words["documentation_unreadable"])
    manual = [words["manual_" + str(number)] for number in range(1, 7)]
    failed = any(item["status"] == "fail" for item in checks)
    warnings = any(item["status"] == "warning" for item in checks)
    return {
        "structurally_valid": not failed,
        "production_ready": None,
        "status": "needs_attention"
        if failed or warnings
        else "structure_passed_acceptance_pending",
        "checks": checks,
        "manual_checks_not_verified": manual,
        "target_code_executed": False,
    }


def scaffold_plugin(
    source,
    output,
    languages=None,
    default_language=None,
    repository=None,
    author=None,
    plugin_name=None,
    description=None,
    *,
    ctx,
):
    """Internal current `create --kind plugin` builder; not a compatibility entry point."""
    from documentation import inspect, language_policy, scaffold

    templates = ctx.templates
    language_policy(Path(output).expanduser().resolve(), languages, default_language)["languages"]
    info = inspect(source)
    if len(info["skills"]) != 1:
        raise failure(
            "one_skill_source",
            detail="A new plugin is created from exactly one skill source",
            path=source,
        )
    source = Path(info["skills"][0])
    output = Path(output).expanduser().absolute()
    if any(part.is_symlink() for part in (output, *output.parents)):
        raise failure("link_in_path", detail="Output path must not contain symlinks", path=output)
    output = output.resolve()
    if output.is_relative_to(source) or source.is_relative_to(output):
        raise failure(
            "output_inside_source",
            detail="Use a separate output repository; existing sources are never moved",
            path=output,
        )
    if output.exists() and any(
        p.name not in (".git", ".idea", ".DS_Store") for p in output.iterdir()
    ):
        raise failure(
            "other_content",
            detail="Output repository is not empty; creation never overwrites",
            path=output,
        )
    name = info["name"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise failure("invalid_name", detail="Source skill name must use lowercase kebab-case")
    plugin_name = plugin_name or name
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", plugin_name):
        raise failure("invalid_name", detail="Plugin name must use lowercase kebab-case")
    files = {}
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        if path.is_symlink():
            raise failure(
                "link_in_path",
                detail=f"Review source symlink before packaging: {relative}",
                path=path,
            )
        if any(part in UNSAFE or part.startswith(".env.") for part in relative.parts):
            raise failure(
                "private_in_source",
                detail=f"Remove private/cache/build paths from input skill: {relative}",
                path=path,
            )
        if path.is_file():
            if path.suffix in (".pem", ".key"):
                raise failure(
                    "private_in_source",
                    detail=f"Private key-like file in source: {relative}",
                    path=path,
                )
            files[str(Path("skills") / name / relative)] = path.read_bytes()
    manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": plugin_name,
        "description": description or ctx.texts.section("generator", "en")["skeleton_description"],
        "extensions": {"io.draftmode.distribution": {"skillRoot": "skills", "catalogs": False}},
    }
    if repository:
        if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise failure(
                "address_not_plain",
                detail="Repository must be a GitHub repository URL",
                address=repository,
            )
        manifest["repository"] = repository
    if author:
        manifest["author"] = {"name": author}
    spec = importlib.util.spec_from_file_location(
        "create_plugin_template", templates / "plugin/sync/scripts/plugin.py"
    )
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    for relative, data in engine.repository_files(manifest).items():
        files[relative] = (json.dumps(data, indent=2) + "\n").encode()
    files["plugin.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    executables = set()
    for part in ("sync", "seed"):
        folder = templates / "plugin" / part
        for path in folder.rglob("*"):
            if path.is_file():
                relative = str(path.relative_to(folder))
                if part == "seed" and relative == "gitignore.txt":
                    relative = ".gitignore"
                files[relative] = path.read_bytes()
                if path.stat().st_mode & 0o111:
                    executables.add(relative)
    for relative in files:
        target = output / relative
        if target.exists() or target.is_symlink():
            raise failure("other_content", detail=f"Existing file: {target}", path=output)
    for relative, content in files.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(content)
        if (
            relative in executables
        ):  # keep the executable bit of a managed file (for example the pre-commit hook)
            target.chmod(target.stat().st_mode | 0o111)
    scaffold(output / "skills" / name, output, name, languages, default_language, ctx=ctx)
    return {"initialized": str(output), "source_preserved": str(source), "production_ready": None}


def add_arguments(parser):
    sub = parser.add_subparsers(dest="command", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--source", type=Path, required=True)


def operate(args, language, out, *, ctx):
    """Prints the result; a repository that needs attention is a result with exit 1, not a failure."""
    result = audit(args.source, ctx=ctx, language=language)
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result["status"] == "needs_attention"


def main(argv, ctx):
    import messages_base
    from workflows import state_helper  # imported late, workflows imports this module

    return messages_base.run(
        "verify",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: state_helper().messages.saved_language(args.source),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(
        0, str(Path(__file__).resolve().parent / "verify")
    )  # the checks, imported as a package
    from runtime_context import resolve

    sys.path.insert(
        1, str(Path(__file__).resolve().parents[2] / "setup/scripts")
    )  # the entry file makes the setup package (state) importable
    sys.exit(main(sys.argv[1:], resolve(__file__)))

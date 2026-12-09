#!/usr/bin/env python3
"""Add a skill to a plugin repository and change the description of one (R62).

The target is always the person's plugin repository, never the installed Manager. The script checks it itself; there is
no gate. All files of one change are written in one rollback-capable transaction. Nothing is committed, pushed, installed
or published, and the content of a skill is never written. The texts of the new files are templates under
skills/skill/templates."""

import json
import os
import re
import sys
from pathlib import Path

TEMPLATES = "skills/skill/templates"  # below the root of the running Manager
# A description that YAML would not read back as the same text when written without quotes.
NEEDS_QUOTES = re.compile(
    r"""^[-?:,\[\]{}#&*!|>'"%@`]|: | \#|:$|^(?i:null|true|false|yes|no|on|off|~)$|^[+.]?\d"""
)
DESCRIPTION = re.compile(r"^description:(.*)$")


def plugin_root(root, *, ctx):
    """(root, manifest) of the plugin repository at `root`; anything else is refused."""
    import workflows as flow

    root = flow.safe_path(root)
    if root.resolve() == ctx.manager_root:
        raise flow.failure("manager_target", path=root)
    path = flow.safe_path(root / "plugin.json")
    try:
        manifest = flow.read(path) if path.is_file() else {}
    except (ValueError, OSError) as exc:
        raise flow.failure("no_plugin_repository", path=root) from exc
    name, description = manifest.get("name"), manifest.get("description")
    if not (
        isinstance(name, str)
        and flow.trusted_verify().NAME.fullmatch(name)
        and isinstance(description, str)
        and description.strip()
    ):
        raise flow.failure("no_plugin_repository", path=root)
    return root, manifest


def check_name(name):
    import workflows as flow

    if not flow.trusted_verify().NAME.fullmatch(name) or name == "_shared":
        raise flow.failure("invalid_name")


def checked_description(description):
    """The description as the one line the frontmatter holds."""
    import workflows as flow

    line = " ".join(description.split())
    if not line:
        raise flow.failure("empty_description")
    return line


def scalar(text):
    return json.dumps(text, ensure_ascii=False) if NEEDS_QUOTES.search(text) else text


def unquoted(value):
    if len(value) > 1 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    if len(value) > 1 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def read_text(path):
    """(path, text) of a regular file of the target, its line endings kept."""
    import workflows as flow

    path = flow.safe_path(path)
    try:
        return path, path.read_bytes().decode("utf-8")
    except UnicodeError as exc:
        raise flow.failure("unsupported_format", path=path) from exc
    except OSError as exc:
        raise flow.failure("unreadable", path=path) from exc


def description_lines(path, text):
    """(lines, start, end, description): the lines of the file and those of the description in its frontmatter, with the
    indented lines that continue it."""
    import workflows as flow

    lines = text.splitlines(keepends=True)
    if lines and lines[0].rstrip() == "---":
        close = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), 0)
        for start in range(1, close):
            found = DESCRIPTION.match(lines[start].rstrip("\r\n"))
            if not found:
                continue
            end = start + 1
            while end < close and lines[end][:1] in (" ", "\t"):
                end += 1
            first = found.group(1).strip()
            rest = [line.strip() for line in lines[start + 1 : end]]
            parts = rest if re.fullmatch(r"[>|][+-]?\d*", first) else [first, *rest]
            value = unquoted(" ".join(part for part in parts if part))
            if value:
                return lines, start, end, value
    raise flow.failure("unsupported_format", path=path)


def description_of(path):
    path, text = read_text(path)
    return description_lines(path, text)[3]


def with_description(path, description):
    """The bytes of the file with only its description replaced."""
    path, text = read_text(path)
    lines, start, end, _ = description_lines(path, text)
    ending = "\r\n" if lines[start].endswith("\r\n") else "\n"
    lines[start:end] = ["description: " + scalar(description) + ending]
    return "".join(lines).encode("utf-8")


def skill_names(root):
    return sorted(path.parent.name for path in (root / "skills").glob("*/SKILL.md"))


def list_skills(root, *, ctx):
    """Name and description of every skill, so that nobody has to read the skill files."""
    root, _ = plugin_root(root, ctx=ctx)
    return {
        "skills": [
            {"name": name, "description": description_of(root / "skills" / name / "SKILL.md")}
            for name in skill_names(root)
        ]
    }


def filled(template, values):
    """One pass over the placeholders, so that a value that looks like one stays as it is."""
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda found: values[found.group(1)], template)


def template(name, *, ctx):
    return (ctx.manager_root / TEMPLATES / name).read_text(encoding="utf-8")


def command_file(name, description, *, ctx):
    values = {"NAME": name, "DESCRIPTION": scalar(description)}
    return filled(template("command.md", ctx=ctx), values).encode("utf-8")


def skill_file(root, plugin, name, description, *, ctx):
    """The new SKILL.md. A reference stands in it only when the file it names exists in the target."""
    parts = json.loads(template("references.json", ctx=ctx))
    values = {"NAME": name, "PLUGIN": plugin, "DESCRIPTION": scalar(description)}
    for section, part in parts.items():
        found = [line for path, line in part["files"].items() if (root / path).is_file()]
        values[section] = "\n".join(found) or part["none"]
    return filled(template("skill.md", ctx=ctx), values).encode("utf-8")


def add(root, name, description, *, message_language=None, ctx):
    """Create the files of a new skill and, with it, the command files the other skills still lack."""
    import workflows as flow

    root, manifest = plugin_root(root, ctx=ctx)
    check_name(name)
    description = checked_description(description)
    folder = root / "skills" / name
    targets = (folder / "SKILL.md", folder / "requires.json", root / "commands" / (name + ".md"))
    for path in targets:
        if flow.safe_path(path).exists():
            raise flow.failure("skill_exists", path=path)
    files = {
        targets[0]: skill_file(root, manifest["name"], name, description, ctx=ctx),
        targets[1]: flow.encode({}),
        targets[2]: command_file(name, description, ctx=ctx),
    }
    others = skill_names(root)
    for other in others:  # with the new skill the plugin has several: each needs its command
        command = flow.safe_path(root / "commands" / (other + ".md"))
        if not command.exists():
            files[command] = command_file(
                other, description_of(root / "skills" / other / "SKILL.md"), ctx=ctx
            )
    changed = flow.apply(files)
    language = flow.state_helper().messages.language_for(root, message_language)
    return {
        "action": "add",
        "skill": name,
        "changed": changed,
        "published": False,
        "result_message": flow.written(root, changed, set(), language, ctx=ctx),
    }


def describe(root, name, description, *, dry_run=False, message_language=None, ctx):
    """Replace the description in SKILL.md and, when there is one, in the command file of the skill. A dry run answers
    with the question that names these files and writes nothing."""
    import workflows as flow

    root, _ = plugin_root(root, ctx=ctx)
    check_name(name)
    description = checked_description(description)
    entry = flow.safe_path(root / "skills" / name / "SKILL.md")
    if not entry.is_file():
        raise flow.failure("skill_missing", path=entry)
    current = description_of(entry)
    files = {entry: with_description(entry, description)}
    command = flow.safe_path(root / "commands" / (name + ".md"))
    if command.exists():
        files[command] = with_description(command, description)
    messages = flow.state_helper().messages
    language = messages.language_for(root, message_language)
    result = {"action": "describe", "skill": name, "from": current, "to": description}
    if dry_run:
        entries = [
            (os.path.relpath(path, root), "change") for path in flow.apply(files, files, plan=True)
        ]
        return dict(
            result,
            changed=[],
            write_request=messages.write_request(entries, language, context=ctx),
            write_declined=messages.write_declined(language, context=ctx, skill="skill"),
        )
    changed = flow.apply(files, files)
    return dict(
        result,
        changed=changed,
        published=False,
        result_message=flow.written(root, changed, set(changed), language, ctx=ctx),
    )


def add_arguments(parser):
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("list", "add", "describe"):
        part = sub.add_parser(command)
        part.add_argument(
            "--root",
            type=Path,
            default=Path.cwd(),
            help="The plugin repository, never the Manager installation",
        )
        if command == "list":
            continue
        part.add_argument("--name", required=True, help="Name of the skill (lowercase kebab-case)")
        part.add_argument("--description", required=True, help="One sentence")
        if command == "describe":
            part.add_argument(
                "--dry-run", action="store_true", help="Write nothing; ask the write question"
            )


def operate(args, language, out, *, ctx):
    if args.command == "list" or getattr(args, "dry_run", False):
        args.changed = "none"  # these write nothing
    if args.command == "list":
        result = list_skills(args.root, ctx=ctx)
    elif args.command == "add":
        result = add(args.root, args.name, args.description, message_language=language, ctx=ctx)
    else:
        result = describe(
            args.root,
            args.name,
            args.description,
            dry_run=args.dry_run,
            message_language=language,
            ctx=ctx,
        )
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


def main(argv, ctx):
    import messages_base
    import workflows as flow

    return messages_base.run(
        "skill",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: flow.state_helper().messages.saved_language(args.root),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared/scripts"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts/verify")
    )  # the checks, imported as a package
    from runtime_context import resolve

    sys.path.insert(
        1, str(Path(__file__).resolve().parents[2] / "setup/scripts")
    )  # the entry file makes the setup package (state) importable
    sys.exit(main(sys.argv[1:], resolve(__file__)))

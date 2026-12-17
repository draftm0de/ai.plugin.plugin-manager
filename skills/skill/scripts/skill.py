"""Add a skill to a plugin repository, change the description of one and bring one to the communication standard (R62).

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
STANDARD = "skills/_shared/references/style.md"  # the communication standard, in the plugin and in the Manager
STANDARD_TOKEN = "../_shared/references/style.md"  # how a SKILL.md names it
READ_FIRST = "## Read first"
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"#{1,2}( |\t|$)")  # a heading of level one or two ends a section
SECOND_LEVEL = re.compile(r"##( |\t|$)")
ANY_HEADING = re.compile(r"#{1,6}( |\t|$)")
ITEM = re.compile(r"( {0,3})([-*+]|\d{1,9}[.)])( |\t|$)")
# A description that YAML would not read back as the same text when written without quotes.
NEEDS_QUOTES = re.compile(
    r"""^[-?:,\[\]{}#&*!|>'"%@`]|: | \#|:$|^(?i:null|true|false|yes|no|on|off|~)$|^[+.]?\d"""
)
DESCRIPTION = re.compile(r"^description:(.*)$")


def plugin_root(root, *, ctx):
    """(root, manifest) of the plugin repository at `root`; anything else, a marketplace included, is refused."""
    import repo

    root = repo.safe_path(root)
    if root.resolve() == ctx.plugin_root:
        raise repo.failure("manager_target", path=root)
    if (root / "marketplace.json").exists():
        raise repo.failure("skill_in_marketplace", path=root)
    path = repo.safe_path(root / "plugin.json")
    try:
        manifest = repo.read(path) if path.is_file() else {}
    except (ValueError, OSError) as exc:
        raise repo.failure("no_plugin_repository", path=root) from exc
    name, description = manifest.get("name"), manifest.get("description")
    if not (
        isinstance(name, str)
        and repo.trusted_verify().NAME.fullmatch(name)
        and isinstance(description, str)
        and description.strip()
    ):
        raise repo.failure("no_plugin_repository", path=root)
    return root, manifest


def check_name(name):
    import repo

    if not repo.trusted_verify().NAME.fullmatch(name) or name == "_shared":
        raise repo.failure("invalid_name")


def checked_description(description):
    """The description as the one line the frontmatter holds."""
    import repo

    line = " ".join(description.split())
    if not line:
        raise repo.failure("empty_description")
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
    import repo

    path = repo.safe_path(path)
    try:
        return path, path.read_bytes().decode("utf-8")
    except UnicodeError as exc:
        raise repo.failure("unsupported_format", path=path) from exc
    except OSError as exc:
        raise repo.failure("unreadable", path=path) from exc


def description_lines(path, text):
    """(lines, start, end, description): the lines of the file and those of the description in its frontmatter, with the
    indented lines that continue it."""
    import repo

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
    raise repo.failure("unsupported_format", path=path)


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
    """Name, description and whether the skill refers to the standard, of every skill, so that nobody has to read the
    skill files."""
    root, _ = plugin_root(root, ctx=ctx)
    skills = []
    for name in skill_names(root):
        path, text = read_text(root / "skills" / name / "SKILL.md")
        skills.append(
            {
                "name": name,
                "description": description_lines(path, text)[3],
                "refers_to_standard": refers_to_standard(text),
            }
        )
    return {"skills": skills}


def filled(template, values):
    """One pass over the placeholders, so that a value that looks like one stays as it is."""
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda found: values[found.group(1)], template)


def template(name, *, ctx):
    return (ctx.plugin_root / TEMPLATES / name).read_text(encoding="utf-8")


def frontmatter_end(lines):
    """The index of the first line after the frontmatter, 0 when the file has none."""
    if lines and lines[0].rstrip() == "---":
        close = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), 0)
        return close + 1 if close else 0
    return 0


def plain_lines(lines):
    """(index, line without its ending) of the lines outside the frontmatter and outside code fences; the lines that open
    or close a fence are left out."""
    fence = None  # (character, length) of the open code fence
    found = []
    for index in range(frontmatter_end(lines), len(lines)):
        line = lines[index].splitlines()[0]
        opened = FENCE.match(line)
        if fence is not None:
            if (
                opened
                and opened.group(1)[0] == fence[0]
                and len(opened.group(1)) >= fence[1]
                and not opened.group(2).strip()
            ):
                fence = None
        elif opened:
            fence = (opened.group(1)[0], len(opened.group(1)))
        else:
            found.append((index, line))
    return found


def refers_to_standard(text):
    """Whether a SKILL.md refers to the communication standard: its path token stands inside the section with the exact
    second-level heading `## Read first`, outside code fences and frontmatter. The section ends at the next heading of
    level one or two."""
    inside = False
    for _, line in plain_lines(text.splitlines(keepends=True)):
        if HEADING.match(line):
            inside = line == READ_FIRST
        elif inside and STANDARD_TOKEN in line:
            return True
    return False


def standard_item(*, ctx):
    """The text of the list item that names the standard, from the template of a new skill."""
    parts = json.loads(template("references.json", ctx=ctx))
    line = next(line for line in parts["READ_FIRST"]["always"] if STANDARD_TOKEN in line)
    return line[2:]


def ending_near(lines, index):
    """The line ending of the file at that place: CRLF when the nearest line with an ending uses it."""
    near = [*reversed(lines[:index]), *lines[index:]]
    line = next((line for line in near if line.endswith("\n")), "")
    return "\r\n" if line.endswith("\r\n") else "\n"


def indent_of(line):
    return len(line) - len(line.lstrip(" \t"))


def item_end(lines, first, limit, base):
    """The index after the last line of the list item that starts at `first`: what is indented deeper than the list, and
    the lines that continue its paragraph."""
    end = first + 1
    while end < limit:
        line = lines[end]
        if not line.strip():
            following = end
            while following < limit and not lines[following].strip():
                following += 1
            if following < limit and indent_of(lines[following]) > base:
                end = following + 1
                continue
            break
        text = line.rstrip("\r\n")
        if indent_of(line) > base or not (
            ITEM.match(text) or FENCE.match(text) or ANY_HEADING.match(text)
        ):
            end += 1
            continue
        break
    return end


def next_item(marker):
    """The marker of the item after one with this marker."""
    number = re.match(r"(\d+)([.)])", marker)
    return f"{int(number.group(1)) + 1}{number.group(2)}" if number else marker


def with_standard_line(text, item):
    """The text with the line that names the standard added, or None when the SKILL.md refers to it already. Only lines
    are inserted, at the end of the list of the section `## Read first`, after its last content, or in a new section
    before the first other second-level heading or at the end of the file; a missing final newline is added first."""
    if refers_to_standard(text):
        return None
    lines = text.splitlines(keepends=True)
    plain = plain_lines(lines)
    headings = [(index, line) for index, line in plain if HEADING.match(line)]
    section = next(
        (position for position, (_, line) in enumerate(headings) if line == READ_FIRST), None
    )
    if section is None:
        start = next((index for index, line in headings if SECOND_LEVEL.match(line)), len(lines))
        lead = [""] if start and lines[start - 1].strip() else []
        block = [*lead, READ_FIRST, "", "- " + item]
    else:
        heading = headings[section][0]
        end = headings[section + 1][0] if section + 1 < len(headings) else len(lines)
        items = [
            (i, ITEM.match(line)) for i, line in plain if heading < i < end and ITEM.match(line)
        ]
        if items:
            base = min(len(found.group(1)) for _, found in items)
            top = [pair for pair in items if len(pair[1].group(1)) == base]
            first, found = top[-1]
            start = item_end(lines, first, end, base)
            loose = len(top) > 1 and not lines[first - 1].strip()
            marker = next_item(found.group(2))
            block = (
                ["", found.group(1) + marker + " " + item]
                if loose
                else [found.group(1) + marker + " " + item]
            )
        else:
            content = [i for i in range(heading + 1, end) if lines[i].strip()]
            start = content[-1] + 1 if content else heading + 1
            block = ["", "- " + item]
    if start < len(lines) and lines[start].strip():
        block.append("")
    ending = ending_near(lines, start)
    lacking = start == len(lines) and lines and lines[-1].splitlines()[0] == lines[-1]
    return (
        "".join(lines[:start])
        + (ending if lacking else "")
        + "".join(line + ending for line in block)
        + "".join(lines[start:])
    )


def standard_file(root, *, ctx):
    """{path: bytes} of the standard from the source of the running Manager when the plugin lacks it, else nothing; an
    existing file is never replaced."""
    import repo

    path = repo.safe_path(root / STANDARD)
    if path.exists():
        return {}
    return {path: (ctx.plugin_root / STANDARD).read_bytes()}


def skill_file(root, plugin, name, description, *, ctx):
    """The new SKILL.md. A reference stands in it only when the file it names exists in the target, except the standard,
    which every new skill names (it is written together with the skill when missing)."""
    parts = json.loads(template("references.json", ctx=ctx))
    values = {"NAME": name, "PLUGIN": plugin, "DESCRIPTION": scalar(description)}
    for section, part in parts.items():
        found = [line for path, line in part["files"].items() if (root / path).is_file()]
        found += part.get("always", [])
        values[section] = "\n".join(found) or part.get("none", "")
    return filled(template("skill.md", ctx=ctx), values).encode("utf-8")


def add(root, name, description, *, message_language=None, ctx):
    """Create the file of a new skill, and the standard it refers to when the plugin lacks it."""
    import repo

    root, manifest = plugin_root(root, ctx=ctx)
    check_name(name)
    description = checked_description(description)
    entry = root / "skills" / name / "SKILL.md"
    if repo.safe_path(entry).exists():
        raise repo.failure("skill_exists", path=entry)
    files = {entry: skill_file(root, manifest["name"], name, description, ctx=ctx)}
    files.update(standard_file(root, ctx=ctx))
    changed = repo.apply(files)
    language = repo.language_for(root, message_language)
    return {
        "action": "add",
        "skill": name,
        "changed": changed,
        "published": False,
        "result_message": repo.written(root, changed, set(), language, ctx=ctx),
    }


def describe(root, name, description, *, dry_run=False, message_language=None, ctx):
    """Replace the description in SKILL.md and, when there is one, in the command file of the skill. A dry run answers
    with the question that names these files and writes nothing."""
    import repo

    root, _ = plugin_root(root, ctx=ctx)
    check_name(name)
    description = checked_description(description)
    entry = repo.safe_path(root / "skills" / name / "SKILL.md")
    if not entry.is_file():
        raise repo.failure("skill_missing", path=entry)
    current = description_of(entry)
    files = {entry: with_description(entry, description)}
    command = repo.safe_path(root / "commands" / (name + ".md"))
    if command.exists():
        files[command] = with_description(command, description)
    language = repo.language_for(root, message_language)
    result = {"action": "describe", "skill": name, "from": current, "to": description}
    if dry_run:
        entries = [
            (os.path.relpath(path, root), "change") for path in repo.apply(files, files, plan=True)
        ]
        return dict(
            result,
            changed=[],
            write_request=repo.write_request(entries, language, context=ctx),
            write_declined=repo.write_declined(language, context=ctx, skill="skill"),
        )
    changed = repo.apply(files, files)
    return dict(
        result,
        changed=changed,
        published=False,
        result_message=repo.written(root, changed, set(changed), language, ctx=ctx),
    )


def standard(root, name, *, dry_run=False, message_language=None, ctx):
    """Bring a skill to the standard: write the standard when the plugin lacks it and add the line that names it to
    SKILL.md when it is not there. What exists is never replaced. A dry run answers with the question that names the
    files and writes nothing."""
    import repo

    root, _ = plugin_root(root, ctx=ctx)
    check_name(name)
    entry = repo.safe_path(root / "skills" / name / "SKILL.md")
    if not entry.is_file():
        raise repo.failure("skill_missing", path=entry)
    files = standard_file(root, ctx=ctx)
    path, text = read_text(entry)
    description_lines(path, text)  # refuses a file that is no skill
    added = with_standard_line(text, standard_item(ctx=ctx))
    replace = set()
    if added is not None:
        files[entry] = added.encode("utf-8")
        replace.add(entry)
    language = repo.language_for(root, message_language)
    result = {"action": "standard", "skill": name}
    if dry_run:
        entries = [
            (os.path.relpath(path, root), "change" if Path(path) in replace else "create")
            for path in repo.apply(files, replace, plan=True)
        ]
        return dict(
            result,
            changed=[],
            write_request=repo.write_request(entries, language, context=ctx),
            write_declined=repo.write_declined(language, context=ctx, skill="skill"),
        )
    changed = repo.apply(files, replace)
    return dict(
        result,
        changed=changed,
        published=False,
        result_message=repo.written(
            root, changed, {path for path in changed if Path(path) in replace}, language, ctx=ctx
        ),
    )


def add_arguments(parser):
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("list", "add", "describe", "standard"):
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
        if command != "standard":
            part.add_argument("--description", required=True, help="One sentence")
        if command in ("describe", "standard"):
            part.add_argument(
                "--dry-run",
                action="store_true",
                help="Write nothing; ask the write question",
            )


def operate(args, language, out, *, ctx):
    if args.command == "list" or getattr(args, "dry_run", False):
        args.changed = "none"  # these write nothing
    if args.command == "list":
        result = list_skills(args.root, ctx=ctx)
    elif args.command == "add":
        result = add(args.root, args.name, args.description, message_language=language, ctx=ctx)
    elif args.command == "standard":
        result = standard(
            args.root, args.name, dry_run=args.dry_run, message_language=language, ctx=ctx
        )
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
    import repo
    from messages import base as messages

    return messages.run(
        "skill",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: repo.saved_language(args.root),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared/scripts"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager/ensure"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts/verify")
    )  # the checks, imported as a package
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

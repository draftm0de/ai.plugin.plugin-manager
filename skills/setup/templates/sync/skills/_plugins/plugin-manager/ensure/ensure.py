"""Bring into a repository what a skill needs, from the template folders of the running plugin (R63).

    ensure.py --skill <name> --target <repository> [--variant <name>] [--only <path prefix> ...] [--apply]

Templates lie in skills/_shared/templates (every skill) and skills/<skill>/templates. The folder below names the kind, the
path below it is the path in the repository:

    seed/     created when missing, never overwritten
    sync/     created when missing, overwritten when content or executable bit differ
    section/  only the section of this plugin, between its markers, is added or updated; {plugin} stands for its name.
              The markers are HTML comments, in a Makefile or *.mk file `#` comments.

With --variant only skills/<skill>/templates/<variant> counts, with the same three folders below it: for a skill that
sets up another kind of repository, which gets nothing of what the other templates bring.

A make.mk attaches a target of its plugin to a shared one without a recipe (`check: check-<plugin>`), so a Makefile
may have a recipe of its own for `check`: make runs both. A section is not written only where make would drop a recipe
or stop: the Makefile has a recipe for a target of a plugin (`check-<plugin>`), or a `::` rule for one of these or a
shared target. The line `conflict <file> <targets>` says so. A Makefile that holds the lines of the section already,
outside any markers, stays as it is.

Without --apply nothing is written and one line per file says what would happen; no line means nothing is to do. With
--apply the whole change is written or none of it, apart from the conflicts. The folder of this script, skills/_plugins/plugin-manager/ensure, is
meant to be copied into other plugins unchanged and needs nothing but the module messages next to it; the templates and
own texts of a plugin in skills/_shared are optional. See README.md."""

import itertools
import os
import re
import sys
import tempfile
from pathlib import Path

KINDS = ("seed", "sync", "section")  # also the order in which they apply
IGNORED = ("__pycache__", ".DS_Store")
MAKEFILES = ("Makefile", "makefile", "GNUmakefile")
ATTACHED = re.compile(
    r"^([\w.-]+)[ \t]*:[ \t]*(\1-[\w.-]+)[ \t]*\r?$", re.MULTILINE
)  # check: check-<plugin>
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def failure(code, **facts):
    from runtime_context import Failure

    return Failure(code, **facts)


def linked(path):
    """The first symbolic link on the way to `path`, else None."""
    return next((p for p in (*reversed(path.parents), path) if p.is_symlink()), None)


def template_files(folder):
    """(relative path, file) of every template below `folder`; a link in it is refused."""
    if folder.is_symlink():
        raise failure("ENSURE_LINK", path=folder)
    found = []
    for current, folders, files in os.walk(folder):
        folders[:] = sorted(name for name in folders if name not in IGNORED)
        for name in [*folders, *sorted(files)]:
            if name not in IGNORED and (Path(current) / name).is_symlink():
                raise failure("ENSURE_LINK", path=Path(current) / name)
        for name in sorted(files):
            if name not in IGNORED:
                path = Path(current) / name
                found.append((path.relative_to(folder).as_posix(), path))
    return found


def templates(skill, only, variant=None, *, ctx):
    """{relative path: {kind: template file}} of the shared templates and those of the skill, or, with a variant, of
    that folder of the skill alone."""
    folder = ctx.plugin_root / "skills" / skill
    if not NAME.fullmatch(skill) or not (folder / "SKILL.md").is_file():
        raise failure("ENSURE_SKILL_MISSING", path=folder)
    bases = (ctx.templates, folder / "templates")
    if variant is not None:
        bases = (folder / "templates" / variant,)
        if not NAME.fullmatch(variant) or variant in KINDS or not bases[0].is_dir():
            raise failure("ENSURE_VARIANT_MISSING", path=bases[0])
    prefixes = [Path(prefix).as_posix() for prefix in only]
    found = {}
    for base in bases:
        for kind in KINDS:
            for relative, source in template_files(base / kind):
                if prefixes and not any(
                    relative == p or relative.startswith(p + "/") for p in prefixes
                ):
                    continue
                kinds = found.setdefault(relative, {})
                if kind in kinds:
                    raise failure("ENSURE_CONFLICT", path=source)
                kinds[kind] = source
    for kinds in found.values():
        if "sync" in kinds and len(kinds) > 1:  # a synced file belongs to its template alone
            raise failure("ENSURE_CONFLICT", path=kinds["sync"])
    return dict(sorted(found.items()))


def target_root(target, *, ctx):
    root = Path(os.path.abspath(Path(target).expanduser()))
    if linked(root):
        raise failure("ENSURE_LINK", path=linked(root))
    if not root.is_dir():
        raise failure("ENSURE_TARGET_MISSING", path=root)
    if root == ctx.plugin_root or ctx.plugin_root in root.parents:
        raise failure("ENSURE_OWN_INSTALLATION", path=root)
    return root


def current(root, relative):
    """(path, bytes or None) of a file in the repository; a link or something that is not a file is refused."""
    path = root / relative
    if linked(path):
        raise failure("ENSURE_LINK", path=linked(path))
    blocking = next((p for p in path.parents if p.exists() and not p.is_dir()), None)
    if blocking or (path.exists() and not path.is_file()):
        raise failure("ENSURE_NOT_A_FILE", path=blocking or path)
    return path, path.read_bytes() if path.exists() else None


def is_makefile(path):
    return path.name in MAKEFILES or path.suffix == ".mk"


def find_section(path, data, plugin):
    """(start marker, end marker, match of the start, match of the end); the matches are None without a section."""
    form = "# %splugin:%s" if is_makefile(path) else "<!-- %splugin:%s -->"
    start, end = ((form % (mark, plugin)).encode() for mark in ("", "/"))
    starts, ends = (
        list(re.finditer(rb"^" + re.escape(marker) + rb"[ \t]*(\r?\n|\Z)", data, re.MULTILINE))
        for marker in (start, end)
    )
    if not starts and not ends:
        return start, end, None, None
    if len(starts) != 1 or len(ends) != 1 or starts[0].start() > ends[0].start():
        raise failure("ENSURE_MARKERS", path=path)
    return start, end, starts[0], ends[0]


def with_section(path, data, body, plugin):
    """`data` with the section of the plugin added at its end or replaced; every other byte stays."""
    data = data or b""
    start, end, first, last = find_section(path, data, plugin)
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    lines = body.replace(b"\r\n", b"\n").rstrip(b"\n").split(b"\n")
    section = newline.join([start, *lines, end])
    if first is None:
        if not data:
            return section + newline
        gap = b"" if data.endswith(newline * 2) else newline * (1 if data.endswith(newline) else 2)
        return data + gap + section + newline
    return data[: first.start()] + section + last.group(1) + data[last.end() :]


def attached_targets(root, skill, variant=None, *, ctx):
    """{(shared target, target of a plugin)} as every make.mk attaches them, in the repository or among all templates of
    the skill."""
    sources = [*root.glob(".plugins/*/make.mk")]
    sources += [
        source
        for relative, kinds in templates(skill, (), variant, ctx=ctx).items()
        if relative.endswith("/make.mk")
        for source in kinds.values()
    ]
    return {
        pair
        for source in sources
        if source.is_file() and not source.is_symlink()
        for pair in ATTACHED.findall(
            source.read_text(encoding="utf-8", errors="replace").replace("{plugin}", ctx.plugin)
        )
    }


def clashing_targets(text, attached):
    """The targets that make could not combine with the `attached` ones: a target of a plugin for which the Makefile
    `text` has a recipe, and any of both kinds that it names in a `::` rule."""
    shared = {name for name, _ in attached}
    plugins = {name for _, name in attached}
    lines, found = text.splitlines(), set()
    for index, line in enumerate(lines):
        rule = re.match(r"([^\t#:=][^#:=]*)(::?)(?![:=])(.*)", line)
        if not rule:
            continue
        targets = set(rule.group(1).split())
        if rule.group(2) == "::":
            found |= targets & (shared | plugins)
        named = targets & plugins
        rest, after = rule.group(3), index + 1
        while rest.endswith("\\") and after < len(lines):  # the prerequisites go on
            rest, after = rest[:-1] + lines[after], after + 1
        while after < len(lines) and (
            not lines[after].strip() or lines[after].startswith("#")
        ):  # neither ends a rule
            after += 1
        if ";" in rest.split("#")[0] or (after < len(lines) and lines[after].startswith("\t")):
            found |= named
    return found


def makefile_section(root, skill, path, before, content, variant=None, *, ctx):
    """What to do with a changed section of an existing Makefile: ("write", None), ("keep", None) when its lines are
    there already, or ("conflict", targets) when make could not combine its rules for them with the shared ones."""
    _, _, first, last = find_section(path, before, ctx.plugin)
    if first is not None:
        return "write", None
    _, _, first, last = find_section(path, content, ctx.plugin)
    body = content[first.end() : last.start()].decode("utf-8", errors="replace")
    text = before.decode("utf-8", errors="replace")
    present = {line.strip() for line in text.splitlines()}
    wanted = [line.strip() for line in body.splitlines() if line.strip()]
    if all(line in present for line in wanted):
        return "keep", None
    clashing = clashing_targets(text, attached_targets(root, skill, variant, ctx=ctx))
    return ("conflict", sorted(clashing)) if clashing else ("write", None)


def plan(skill, target, only, variant=None, *, ctx):
    """(root, changes): every file that would be written, as (verb, relative, path, content, executable). A conflict is
    listed as ("conflict", "<file> <targets>", path, None, None) and is not written. Writes nothing; everything that can
    be refused is refused here."""
    found = templates(skill, only, variant, ctx=ctx)
    root = target_root(target, ctx=ctx)
    changes = []
    for relative, kinds in found.items():
        path, before = current(root, relative)
        content, executable = before, None
        for kind in KINDS:
            if kind not in kinds:
                continue
            source = kinds[kind]
            body = source.read_bytes()
            if kind != "sync":
                body = body.replace(b"{plugin}", ctx.plugin.encode())
            if kind == "sync":
                content, executable = body, bool(source.stat().st_mode & 0o111)
            elif kind == "section":
                content = with_section(path, content, body, ctx.plugin)
            elif content is None:
                content, executable = body, bool(source.stat().st_mode & 0o111)
        mode_differs = (
            "sync" in kinds
            and before is not None
            and bool(path.stat().st_mode & 0o111) != executable
        )
        if content == before and not mode_differs:
            continue
        if before is not None and "section" in kinds and path.name in MAKEFILES:
            action, targets = makefile_section(root, skill, path, before, content, variant, ctx=ctx)
            if action == "keep":
                continue
            if action == "conflict":
                named = "{} {}".format(relative, ", ".join(targets))
                changes.append(("conflict", named, path, None, None))
                continue
        verb = "create" if before is None else "update" if "sync" in kinds else "section"
        changes.append((verb, relative, path, content, executable))
    return root, changes


def new_mode(path, executable):
    """The mode of the written file: an existing one keeps its own, apart from the executable bit a template sets."""
    if path.exists():
        mode = path.stat().st_mode & 0o777
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    if executable is None:
        return mode
    return mode | ((mode & 0o444) >> 2) if executable else mode & ~0o111


def replace_file(path, content, mode):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(content)
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def apply(changes):
    """Write every change or none: on a failed write the files and folders are as before."""
    done, created = [], []
    try:
        for verb, _, path, content, executable in changes:
            if verb == "conflict":
                continue
            missing = []
            for parent in path.parents:
                if parent.exists():
                    break
                missing.append(parent)
            path.parent.mkdir(parents=True, exist_ok=True)
            created.extend(reversed(missing))
            previous = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
            replace_file(path, content, new_mode(path, executable))
            done.append((path, previous))
    except OSError as exc:
        for path, previous in reversed(done):
            if previous is None:
                path.unlink()
            else:
                replace_file(path, *previous)
        for folder in reversed(created):
            try:
                folder.rmdir()
            except OSError:
                pass
        raise failure("ENSURE_WRITE_FAILED", path=path, changed="none") from exc


def add_arguments(parser):
    parser.add_argument("--skill", required=True, help="The skill that needs the files")
    parser.add_argument("--target", type=Path, required=True, help="The repository")
    parser.add_argument("--variant", help="Only the templates of this folder of the skill")
    parser.add_argument("--only", action="append", default=[], help="Only paths below this one")
    parser.add_argument("--apply", action="store_true", help="Write; without it nothing is written")


def operate(args, out, *, ctx):
    args.changed = "none"  # a refusal comes before the first write, a failed write is rolled back
    _, changes = plan(args.skill, args.target, args.only, args.variant, ctx=ctx)
    if args.apply:
        apply(changes)
    for verb, relative, *_ in changes:
        out.write(f"{verb} {relative}\n")


def called_skill(argv, *, ctx):
    """The skill the arguments name, when the plugin has it; else None."""
    values = [value for option, value in itertools.pairwise(argv) if option == "--skill"]
    name = values[-1] if values else ""
    if NAME.fullmatch(name) and (ctx.plugin_root / "skills" / name / "SKILL.md").is_file():
        return name
    return None


def main(argv, ctx):
    from messages import base as messages

    # A failure names the call the person made, which is the skill, not this script. Without a skill of the plugin there
    # is no call to name: the plugin is left out, and with it the request to call again.
    skill = called_skill(argv, ctx=ctx)
    return messages.run(
        skill or "ensure",
        argv,
        ctx.plugin if skill else None,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: messages.saved_language_in(args.target),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent)]  # runtime_context; the module messages
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

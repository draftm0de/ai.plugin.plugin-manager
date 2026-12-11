"""What the checks in this folder share: reading repository files without following symlinks or running code. Managed by the plugin manager: do not edit."""

import json
import re
import sys
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ACTIONS = ("verify",)  # the actions of a skill that run the checks


def strict_json(text, path):
    """Reject ambiguous or non-round-trippable JSON before planning writes; `path` names the file in the coded failure."""

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise failure("FILE_AMBIGUOUS", path=str(path))
            result[key] = value
        return result

    def invalid_constant(value):
        raise failure("FILE_AMBIGUOUS", path=str(path))

    def finite_number(value):
        import math
        from decimal import Decimal

        number = float(value)
        if not math.isfinite(number) or Decimal(value) != Decimal(str(number)):
            raise failure("FILE_AMBIGUOUS", path=str(path))
        return number

    try:
        return json.loads(
            text,
            object_pairs_hook=unique,
            parse_constant=invalid_constant,
            parse_float=finite_number,
        )
    except json.JSONDecodeError as exc:
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(path)) from exc


def safe(root, relative):
    if (
        not isinstance(relative, str)
        or Path(relative).is_absolute()
        or ".." in Path(relative).parts
    ):
        raise failure("SOURCE_PATH_UNSAFE", path=str(relative))
    path = root
    for part in Path(relative).parts:
        path /= part
        if path.is_symlink():
            raise failure("SOURCE_PATH_UNSAFE", path=str(root / relative))
    return path


def read(root, relative):
    path = safe(root, relative)
    data = strict_json(path.read_text(), path)
    if not isinstance(data, dict):
        raise failure("FILE_FORMAT_UNSUPPORTED", path=str(path))
    return data


def skeleton_marker(text, python=False):
    marker = "<!-- plugin-skeleton: unimplemented -->"
    if python:
        import io
        import tokenize

        try:
            return next(
                (
                    t.start[0]
                    for t in tokenize.generate_tokens(io.StringIO(text).readline)
                    if t.type == tokenize.COMMENT
                    and t.string.lstrip("#").strip() == marker
                ),
                None,
            )
        except (tokenize.TokenError, IndentationError):
            return None
    fence = None
    for line_number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        match = re.match(r"^(`{3,}|~{3,})", stripped)
        if match:
            token = match.group(1)
            if fence is None:
                fence = token
            elif (
                token[0] == fence[0]
                and len(token) >= len(fence)
                and not stripped[len(token) :].strip()
            ):
                fence = None
            continue
        if fence is None and line == line.lstrip() and stripped == marker:
            return line_number
    return None


def failure(code, **facts):
    """A failure with a message code (messages.md); still a ValueError for callers that catch one. messages is on sys.path
    when this runs: the importing script or run_command put it there."""
    from messages import base as messages

    return type("Failure", (messages.Failure, ValueError), {})(code, **facts)


class Problems(ValueError):
    """Several coded failures of one check, found together: each becomes one finding (see `findings`)."""

    def __init__(self, found):
        super().__init__("; ".join(item.code for item in found))
        self.failures = list(found)


def kind_of(root, kind="auto"):
    """The checked kind of the repository root; ambiguous or mismatching roots are refused with a coded failure, which
    the command frame prints as the finished message: call it before a check that turns errors into findings."""
    if not root.is_dir():
        raise failure("REPOSITORY_FOLDER_MISSING", path=str(root))
    has_plugin = (root / "plugin.json").is_file()
    has_marketplace = (root / "marketplace.json").is_file()
    if kind == "auto":
        if has_plugin == has_marketplace:
            raise failure("KIND_NOT_CLEAR", path=str(root))
        return "plugin" if has_plugin else "marketplace"
    if kind == "plugin" and not has_plugin:
        raise failure("KIND_NOT_PLUGIN", path=str(root))
    if kind == "marketplace" and not has_marketplace:
        raise failure("KIND_NOT_MARKETPLACE", path=str(root))
    return kind


def finding(error, texts, language="en"):
    """The finding of a check for an error: its finished message in the message language when the texts are given (the
    command frame gives them), a failure without a code as the message for a cause that is not known, without texts the
    error as it is. A check only reads, so even then nothing was changed. `texts.action` is the action of the caller (--skill),
    else verify."""
    if texts is None:
        return str(error)
    from messages import base as messages

    if not hasattr(error, "code"):
        error = messages.Failure("UNKNOWN")
    return messages.failure_message(
        texts, error, language, None, getattr(texts, "action", "verify"), changed="none"
    )


def findings(error, texts, language="en"):
    """The findings of a check for an error: one for each failure of a `Problems`, else the one of `finding`."""
    return [
        finding(item, texts, language) for item in getattr(error, "failures", [error])
    ]


def outcome(check, source, run, texts, language="en"):
    """One check as a result: what `run(root)` returns, or its findings (coded failures and files that cannot be read). Any
    other error was not foreseen: it is no finding and reaches the command frame."""
    from messages import base as messages

    root = Path(source).expanduser().resolve()
    try:
        return dict(
            run(root) or {},
            valid=True,
            check=check,
            source=str(root),
            target_code_executed=False,
        )
    except (messages.Failure, Problems, OSError, UnicodeError) as exc:
        return {
            "valid": False,
            "check": check,
            "source": str(root),
            "errors": findings(exc, texts, language),
            "target_code_executed": False,
        }


def run_command(entry_file, argv, configure, operate, action="verify"):
    """The command frame of a check script: a bad call or an unforeseen failure ends as the finished message of the standard
    (messages.run, exit 1); a check that finds problems stays a result with exit 1. `entry_file` is the `__file__` of the
    entry script, which is the only place that reads it. In the Manager's own runtime the messages module lies below
    skills/_plugins (then the plugin of the skill is named in the message); in the copy a repository runs from its tools
    folder, module and texts lie next to the folder of the checks (no skill to call). `operate(args, language, out)` returns true when the check found problems; its
    `language` is that of the call, else English, as in CI. A failure speaks the language of the call, else the one saved in
    the checked repository, else English (`args.failure_language`). `--skill` names the action of the caller, else `action`.
    A failure of a check says that nothing was changed unless the script sets `args.changed`."""
    folder = Path(entry_file).resolve().parent
    own = (folder.parents[2] / "_plugins/plugin-manager/messages/base.py").is_file()
    modules = folder.parents[2] / "_plugins/plugin-manager" if own else folder.parent
    if str(modules) not in sys.path:
        sys.path.insert(0, str(modules))
    from messages import base as messages

    plugin = messages.plugin_name_from(entry_file) if own else None
    texts = (
        messages.Texts.of(folder.parents[2])
        if own
        else messages.Texts(folder.parent / "messages/texts", folder.parent / "texts")
    )

    argv = sys.argv[1:] if argv is None else argv
    skill = next(
        (
            argv[i + 1]
            for i, item in enumerate(argv[:-1])
            if item == "--skill" and argv[i + 1] in ACTIONS
        ),
        None,
    )

    def options(parser):
        parser.add_argument("--skill", choices=ACTIONS)
        configure(parser)

    def body(args, language, out):
        args.texts = texts  # the checks word a coded failure of the call as a finding
        if skill:
            texts.action = skill
        args.failure_language, args.changed = language, "none"
        return operate(args, messages.pick_language(args.message_language), out)

    return messages.run(
        skill or action,
        argv,
        plugin,
        sys.stdout,
        sys.stderr,
        options,
        body,
        texts,
        saved_language=lambda args: messages.saved_language_in(args.source),
    )

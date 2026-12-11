#!/usr/bin/env python3
"""The fixed questions of the skills and the operator language of a project.

questions        write-free: every question with its choices, in the language saved in the folder
language         save the operator language of a folder that has none; adds its ignore rule to .gitignore
change-language  change the saved operator language when the person asked for it

Nothing else is written, and a failed call leaves the folder as it was."""

import json
import sys
from pathlib import Path


def questions(language, texts, plugin):
    """Every question in one language: {id: {question, choices}}, plus the two fixed choices of a write question. The name of
    the running plugin replaces {plugin}; it comes from the context, never from the wording."""
    from messages import base as messages

    picked = messages.pick_language(language)
    found = {
        key: dict(entry, question=entry["question"].replace("{plugin}", plugin))
        for key, entry in texts.section("questions", picked).items()
    }
    # asked before any language is known, therefore in both
    found["language"] = texts.neutral("language_question")
    found["write"] = {
        "question": "{write_request}",
        "choices": texts.section("yes_no", picked),
    }
    return found


def project(target, *, ctx):
    """The folder whose preference counts: an existing folder, never the installation of this plugin."""
    import repo

    path = Path(target).expanduser().absolute()
    if path.is_symlink():
        raise repo.failure("link_in_path", path=path)
    root = path.resolve()
    if not root.is_dir():
        raise repo.failure("folder_missing", path=root)
    if root == ctx.plugin_root:
        raise repo.failure("manager_target", path=root)
    return root


def saved(root):
    """The saved operator language or None; an unusable preference file is a coded failure."""
    import operator_language
    from messages import base as messages

    try:
        return operator_language.preference(root)["operator_language"]
    except operator_language.OperatorLanguageError as exc:
        raise messages.Failure(exc.code, **exc.facts) from None


def save(root, language):
    import operator_language
    from messages import base as messages

    try:
        operator_language.preference(root, language)
    except operator_language.OperatorLanguageError as exc:
        raise messages.Failure(exc.code, **exc.facts) from None


def checked_tag(language):
    import operator_language
    from messages import base as messages

    try:
        operator_language.validate_language(language)
    except operator_language.OperatorLanguageError as exc:
        raise messages.Failure(exc.code, **exc.facts) from None


def ignore_rule(root):
    """(path, bytes) of `.gitignore` with the rule for the preference file, or None when it is there already."""
    import operator_language
    import repo

    path = repo.safe_path(root / ".gitignore")
    if path.exists() and not path.is_file():
        raise repo.failure("wrong_type", path=path)
    try:
        text = path.read_bytes().decode("utf-8") if path.exists() else ""
    except UnicodeDecodeError:
        raise repo.failure("unsupported_format", path=path) from None
    if operator_language.IGNORE_RULE in [
        line.rstrip("\r") for line in text.split("\n")
    ]:
        return None
    newline = "\r\n" if "\r\n" in text else "\n"
    separator = "" if text == "" or text.endswith("\n") else newline
    return path, (text + separator + operator_language.IGNORE_RULE + newline).encode(
        "utf-8"
    )


def set_language(target, language, *, ctx):
    """Save the language of a folder that has none; a saved one stays. The ignore rule is written first."""
    import repo

    root = project(target, ctx=ctx)
    checked_tag(language)
    current = saved(root)  # every conflict is found before the first write
    planned = ignore_rule(root)
    before = planned and planned[0].exists() and planned[0].read_bytes()
    if planned:
        repo.apply({planned[0]: planned[1]}, {planned[0]})
    if current is None:
        try:
            save(root, language)
        except Exception:
            if planned and before is False:
                planned[0].unlink()
            elif planned:
                planned[0].write_bytes(before)
            raise
    return {
        "operation": "language",
        "ok": True,
        "operator_language": current or language,
        "saved": current is None,
    }


def change_language(target, language, *, ctx):
    """The explicit change of a saved language; an identical one writes nothing."""
    import operator_language
    import repo
    from messages import base as messages

    root = project(target, ctx=ctx)
    checked_tag(language)
    previous = saved(root)
    if previous is None:
        raise repo.failure("language_not_saved", path=root / operator_language.PATH)
    if previous != language:
        save(root, language)
    words = ctx.texts.section("language_change", messages.pick_language(language))
    return {
        "operation": "change-language",
        "ok": True,
        "operator_language": language,
        "changed": previous != language,
        "result_message": words[
            "changed" if previous != language else "unchanged"
        ].format(language=language, previous=previous),
    }


def add_arguments(parser):
    commands = parser.add_subparsers(dest="operation", required=True)
    for name, text in (
        ("questions", "Write-free: every question of the skills with its choices"),
        ("language", "Save the operator language of a folder that has none"),
        ("change-language", "Change the saved operator language on request"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument(
            "--target", required=True, help="Explicitly selected folder"
        )
        if name != "questions":
            command.add_argument(
                "--language", required=True, help="Language tag (de, en, pt-BR)"
            )


def operate(args, language, out, *, ctx):
    import repo

    if args.operation == "questions":
        args.changed = "none"
        picked = repo.saved_language(args.target) or language
        result = {
            "operation": "questions",
            "ok": True,
            "language": picked,
            "questions": questions(picked, ctx.texts, ctx.plugin),
        }
    elif args.operation == "language":
        result = set_language(args.target, args.language, ctx=ctx)
    else:
        result = change_language(args.target, args.language, ctx=ctx)
    out.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


def main(argv, ctx):
    import repo
    from messages import base as messages

    return messages.run(
        "setup",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: repo.saved_language(args.target),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    # isolated mode (-I) does not put the scripts folders on the import path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared/scripts"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager/ensure")
    )
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager")
    )
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

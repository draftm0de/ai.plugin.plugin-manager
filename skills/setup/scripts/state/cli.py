"""Command line of the setup state helper. It starts through the command frame of messages_base: a failed operation prints
only its finished message on stderr (exit 1); `status`, `gate` and `questions` answer with JSON."""

import json
import sys

import messages_base

from . import detection, messages, preferences, questions, recording, reporting, skeleton, syncing
from .context import Context


def add_arguments(parser):
    commands = parser.add_subparsers(dest="operation", required=True)
    read = commands.add_parser(
        "status", help="Write-free inspection of language and development files"
    )
    add = commands.add_parser(
        "setup",
        help="Add missing files and the two ignore rules, update untouched copies, remove owned files whose source is gone, record language and ownership lock",
    )
    only = commands.add_parser(
        "language", help="Fresh folder without plugin.json: save the operator language"
    )
    only.add_argument("--language", required=True, help="Explicitly selected operator language tag")
    swap = commands.add_parser(
        "change-language",
        help="Explicit change of the operator language already saved for this project",
    )
    swap.add_argument(
        "--language",
        required=True,
        help="The operator language the person asked for (de, en, pt-BR)",
    )
    mark = commands.add_parser(
        "record", help="Write the configuration evidence after a successful configuration run"
    )
    mark.add_argument(
        "--kind",
        required=True,
        help="Configured kind (a directory with a manifest under templates/, for the Manager plugin or marketplace)",
    )
    mark.add_argument("--artifact", required=True, help="Name of the created plugin or marketplace")
    product = commands.add_parser(
        "product",
        help="Write-free: stop with the finished message when the folder already holds a plugin.json",
    )
    closed = commands.add_parser(
        "gate",
        help="Write-free: is the workpackage ready for a writing skill other than setup (exit 1 if not)",
    )
    closed.add_argument(
        "--action",
        required=True,
        choices=("docs", "modify"),
        help="The gated skill; names it in the stop message",
    )
    catalogue = commands.add_parser(
        "questions",
        help="Write-free: every question of the skills with its choices, in one language",
    )
    catalogue.add_argument(
        "--target", required=True, help="Folder whose saved operator language counts"
    )
    decide = commands.add_parser(
        "sync", help="Apply one explicit keep/adopt decision for a deviating managed file"
    )
    decide.add_argument(
        "--decision",
        required=True,
        choices=("keep", "adopt", "delete"),
        help="keep: keep local file; adopt: take template (content question); delete: remove the file (removal question)",
    )
    decide.add_argument(
        "--path", required=True, help="Managed file path from status sync.decisions"
    )
    decide.add_argument(
        "--source-hash",
        required=True,
        help="source_hash shown by status for this decision, or the literal removed for a removal question",
    )
    decide.add_argument(
        "--local-hash", required=True, help="local_hash shown by status for this decision"
    )
    for sub in (read, product, closed, add, only, swap, decide, mark):
        sub.add_argument("--target", required=True, help="Explicitly selected folder")
    add.add_argument("--language", help="Explicitly selected operator language tag (de, en, pt-BR)")


def operate(args, language, out, *, shared):
    """Prints the answer of the operation and returns 1 when the answer is a stop (a closed gate, a conflict of `status`).
    The operations that only read (`questions`, `status`, `gate`, `product`) change nothing, even when they fail."""
    if args.operation in ("questions", "status", "gate", "product"):
        args.changed = "none"
    if args.operation == "questions":
        language = messages.saved_language(args.target) or language
        out.write(
            json.dumps(
                {
                    "operation": "questions",
                    "ok": True,
                    "language": language,
                    "questions": questions.questions(language, shared.texts, shared.plugin),
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n"
        )
        return 0
    if args.operation == "status":
        result = reporting.read_status(shared, shared.plugin, args.target, language)
    else:
        ctx = Context(shared, shared.plugin)
        result = {
            "product": lambda: detection.refuse_existing_plugin(ctx, args.target),
            "gate": lambda: reporting.gate(ctx, args.target, args.action, language),
            "record": lambda: recording.record(ctx, args.target, args.kind, args.artifact),
            "setup": lambda: skeleton.setup(ctx, args.target, args.language),
            "language": lambda: preferences.language_only(ctx, args.target, args.language),
            "change-language": lambda: preferences.change_language(ctx, args.target, args.language),
            "sync": lambda: syncing.sync(
                ctx, args.target, args.decision, args.path, args.source_hash, args.local_hash
            ),
        }[args.operation]()
    out.write(json.dumps(result, indent=2) + "\n")
    return 0 if result["ok"] else 1


def main(argv, shared):
    """Command line. `shared` is the context the entry file resolved; the command line has no option for it."""
    return messages_base.run(
        "setup",
        argv,
        shared.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, shared=shared),
        shared.texts,
        saved_language=lambda args: (
            messages.saved_language(args.target) if hasattr(args, "target") else None
        ),
    )

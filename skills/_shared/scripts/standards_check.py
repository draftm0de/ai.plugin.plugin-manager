#!/usr/bin/env python3
"""Standards check of the Manager: the managed standards and AGENTS.md of a repository are present, unchanged and not
copied, compared with the hashes of the Manager's own manifests. Read-only.
Usage: python3 -B standards_check.py --source <repository> [--kind auto|plugin|marketplace]"""

import json
import sys
from pathlib import Path


def add_arguments(parser):
    from common import ACTIONS

    parser.add_argument("--source", type=Path, default=Path.cwd(), help="Project repository root")
    parser.add_argument("--kind", choices=["auto", "plugin", "marketplace"], default="auto")
    parser.add_argument("--skill", choices=ACTIONS)


def operate(args, language, out, *, ctx):
    """Prints the result; a repository with findings is a result with exit 1, not a failure."""
    import verify
    from common import kind_of, outcome

    args.changed = "none"
    if args.skill:
        ctx.texts.action = args.skill

    def check(root):
        kind = kind_of(root, args.kind)
        verify.standards(root, kind, verify.managed_files(kind, ctx=ctx))

    result = outcome("standards", args.source, check, ctx.texts, language)
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return not result["valid"]


def main(argv, ctx):
    import messages_base
    from common import ACTIONS

    skill = next(
        (
            argv[i + 1]
            for i, item in enumerate(argv[:-1])
            if item == "--skill" and argv[i + 1] in ACTIONS
        ),
        "verify",
    )
    return messages_base.run(
        skill,
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(
            args, messages_base.pick_language(args.message_language), out, ctx=ctx
        ),
        ctx.texts,
        saved_language=lambda args: messages_base.saved_language_in(args.source),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent / "verify"))
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

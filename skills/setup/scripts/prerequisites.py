#!/usr/bin/env python3
"""Write-free check at the start of setup, the same for both kinds: the folder is itself a Git repository with a GitHub
address. A folder that is no repository gets the message with both steps. Reads Git; changes nothing.

Kept apart from the state helper (setup_state.py), which runs no Git, and from the generator (workflows.py), which
only creates and associates. The Git checks themselves are those of the generator.
"""

import json
import sys
from pathlib import Path


def prerequisites(root):
    import workflows as flow

    root = Path(root).resolve()
    if flow.git(root, "rev-parse", "--show-toplevel") is None:
        raise flow.failure("no_repository", path=root, repo=flow.suggested_repository(root))
    flow.git_repository(root)
    return {"action": "prerequisites", "ok": True, "changed": False}


def add_arguments(parser):
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="User project root, never manager installation",
    )
    parser.add_argument(
        "--changed",
        choices=("none", "language"),
        help="What the call already saved before this check (a fact of the failure message)",
    )


def operate(args, language, out):
    out.write(json.dumps(prerequisites(args.root), ensure_ascii=False, indent=2) + "\n")


def main(argv, ctx):
    import messages_base
    import workflows as flow

    return messages_base.run(
        "setup",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        operate,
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

    sys.exit(main(sys.argv[1:], resolve(__file__)))

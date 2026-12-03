#!/usr/bin/env python3
"""Standards check of the Manager: the managed standards and AGENTS.md of a repository are present, unchanged and not
copied, compared with the hashes of the Manager's own manifests. Read-only.
Usage: python3 -B standards_check.py --source <repository> [--kind auto|plugin|marketplace]"""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the entry file locates its own scripts folder
import messages_base  # noqa: E402
import verify  # noqa: E402  (the checks as one package; puts its folder on the path)
from common import kind_of, outcome  # noqa: E402
from runtime_context import resolve  # noqa: E402


def add_arguments(parser):
    parser.add_argument('--source', type=Path, default=Path.cwd(), help='Project repository root')
    parser.add_argument('--kind', choices=['auto', 'plugin', 'marketplace'], default='auto')


def operate(args, language, out, *, ctx):
    """Prints the result; a repository with findings is a result with exit 1, not a failure."""
    def check(root):
        kind = kind_of(root, args.kind)
        verify.standards(root, kind, verify.managed_files(kind, ctx=ctx))
    result = outcome('standards', args.source, check, ctx.texts, language)
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return not result['valid']


def main(argv, ctx):
    return messages_base.run('verify', argv, ctx.plugin, sys.stdout, sys.stderr, add_arguments,
                             lambda args, language, out: operate(args, language, out, ctx=ctx), ctx.texts)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], resolve(__file__)))

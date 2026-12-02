#!/usr/bin/env python3
"""Write-free check at the start of setup, the same for both kinds: the folder is itself a Git repository with a GitHub
address. A folder that is no repository gets the message with both steps. Reads Git; changes nothing.

Kept apart from the state helper (setup_state.py), which runs no Git, and from the generator (workflows.py), which
only creates and associates. The Git checks themselves are those of the generator.
"""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '_shared/scripts'))

import workflows as flow  # noqa: E402


def prerequisites(root):
    root = Path(root).resolve()
    if flow.git(root, 'rev-parse', '--show-toplevel') is None:
        raise flow.failure('no_repository', path=root, repo=flow.suggested_repository(root))
    flow.git_repository(root)
    return {'action': 'prerequisites', 'ok': True, 'changed': False}


def main(argv, ctx):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='User project root, never manager installation')
    parser.add_argument('--message-language', choices=('de', 'en'), help='Language of an error message when no operator language is saved')
    parser.add_argument('--changed', choices=('none', 'language'), help='What the call already saved before this check (named in the message)')
    args = parser.parse_args(argv)
    try:
        print(json.dumps(prerequisites(args.root), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:  # a failing Git is turned into a coded failure by flow.git
        # the saved operator language decides, whatever the call says
        language = flow.state_helper(ctx).messages.saved_language(args.root) or args.message_language
        return flow.report_failure(exc, 'setup', args.root, language, args.changed, ctx=ctx)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], flow.resolve(__file__)))

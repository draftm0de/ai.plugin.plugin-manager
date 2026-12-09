"""Test driver: runs the REAL setup state command line in isolated mode with mock data given as a context.

Usage: python3 -B -I run_state.py <scripts-dir> <source-root|-> <manager-root|-> <plugin|-> <cli arguments...>
The production command line has no option for the data root; this driver passes it in code, like an in-process test."""

import sys
from pathlib import Path


def run():
    scripts, source_root, manager_root, plugin, *argv = sys.argv[1:]
    sys.dont_write_bytecode = True
    sys.path.insert(0, scripts)
    sys.path.insert(
        0, str(Path(scripts).resolve().parents[1] / "_shared/scripts")
    )  # messages_base, as setup_state.py does
    sys.path.insert(
        0, str(Path(scripts).resolve().parents[1] / "_shared/scripts/verify")
    )  # the checks, as setup_state.py does
    from runtime_context import resolve
    from state import main

    shared = resolve(
        Path(scripts).resolve() / "setup_state.py",
        data=None if source_root == "-" else Path(source_root),
        manager_root=None if manager_root == "-" else Path(manager_root),
        plugin=None if plugin == "-" else plugin,
    )
    sys.exit(main(argv, shared))


run()

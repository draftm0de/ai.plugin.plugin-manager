#!/usr/bin/env python3
"""Check and set up the workpackage of a selected folder for the running plugin (its name comes from plugin.json).

Configuration evidence (.project/plugins/<plugin>/config.json) and skeleton ownership evidence
(.project/plugins/<plugin>/skeleton.json) are kept per running plugin. An untouched copy whose source changed
is updated after the yes to the write question; any other deviating file only on an explicit sync decision. Writes are limited to missing files/directories, the two
ignore rules (R11), the operator preference (through operator_language.py), the configuration evidence and the skeleton evidence; a managed file whose source was
removed is deleted only when the lock proves it untouched, otherwise on the person's decision (R12).

Thin entry: the logic lives in the package next to this file (state/). Isolated mode (-I) does not put this
folder on the import path, so it is added explicitly.
"""

import sys
from pathlib import Path


def run():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts")
    )  # messages_base
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_shared/scripts" / "verify")
    )  # the checks, imported as a package by the template sources
    from runtime_context import resolve
    from state import main

    sys.exit(main(sys.argv[1:], resolve(__file__)))


if __name__ == "__main__":
    run()

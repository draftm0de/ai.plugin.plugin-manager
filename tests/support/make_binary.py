"""The `make` the tests run: a real binary, not the `/usr/bin/make` shim of macOS.

The shim asks `xcrun` for the developer tools and writes a cache file below `/var/folders/`, which a sandbox refuses; it
then prints an error to stderr although `make` itself worked. The tests assert an empty stderr, so they take a real
binary where one is installed and the first `make` of the path otherwise."""

import shutil
from pathlib import Path

CANDIDATES = (
    "/Library/Developer/CommandLineTools/usr/bin/make",
    "/opt/homebrew/bin/gmake",
)


def find_make():
    for candidate in CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return shutil.which("make")

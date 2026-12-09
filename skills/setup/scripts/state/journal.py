"""What one write phase changed, so that a failed write is taken back."""

import os
import stat

from . import fsafe

DIRECTORY = (
    "dir",
    None,
)  # a folder created by the own write: its mode is not compared, and only an empty one is removed


def file(mode, data):
    return ("file", mode, data)


def snapshot(path):
    """What stands at path: None (nothing), ('dir', mode), ('file', mode, bytes) or ('other', mode) for a link, a special
    or an unreadable file. It never fails on these, so that the write itself reports them."""
    info = fsafe.lstat(path)
    if info is None:
        return None
    if stat.S_ISDIR(info.st_mode):
        return ("dir", stat.S_IMODE(info.st_mode))
    if stat.S_ISREG(info.st_mode):
        try:
            return ("file", stat.S_IMODE(info.st_mode), path.read_bytes())
        except OSError:
            pass
    return ("other", stat.S_IMODE(info.st_mode))


class Journal:
    def __init__(self):
        self.entries = []
        self.complete = True

    def note(self, path, before, after):
        """Call after an own change of path, with what the write replaced and what it was meant to leave. `after` is never
        read back from the disk: a write of others in between must not count as the own one."""
        if after != before:
            self.entries.append((path, before, after))

    def rollback(self):
        """Undo in reverse order. A path that changed since the own write is left alone; True when everything is as before."""
        while self.entries:
            path, before, after = self.entries.pop()
            try:
                self._restore(path, before, after)
            except (OSError, ValueError):
                self.complete = False
        return self.complete

    def _restore(self, path, before, after):
        current = snapshot(path)
        if current == before:
            return
        own = (
            current is not None and current[0] == "dir" if after == DIRECTORY else current == after
        )
        if not own:
            self.complete = False
        elif before is None:
            os.rmdir(path) if after == DIRECTORY else os.unlink(path)
        elif before[0] == "dir":
            os.mkdir(path)
            os.chmod(path, before[1])
        else:
            fsafe.atomic_write(path, before[2], before[1])

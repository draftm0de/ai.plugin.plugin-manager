"""Read a validated plugin-relative source in a stable local tree."""

from functools import partial
from stat import S_ISREG

from ..engine import Failure


def reader(context):
    return partial(_read, context.paths.plugin_root)


def _read(root, source):
    path = root / source
    try:
        if path.resolve(strict=True) != path or not S_ISREG(path.lstat().st_mode):
            raise Failure("checksum_source", path=source)
        return path.read_bytes()
    except (OSError, RuntimeError) as exc:
        raise Failure("checksum_source", path=source) from exc

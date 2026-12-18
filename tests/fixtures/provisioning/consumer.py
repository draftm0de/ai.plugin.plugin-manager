"""Public Python calls in a consumer with no repository imports."""

import json
import os
import sys

from plugin_manager import Failure, checksum, compare

stat = os.stat


def different_owner(path, **kwargs):
    info = stat(path, **kwargs)
    return os.stat_result((*info[:4], info.st_uid + 1, info.st_gid + 1, *info[6:]))


def different_link_owner(path, **kwargs):
    return different_owner(path, follow_symlinks=False, **kwargs)


def invoke(context):
    data = json.load(sys.stdin)
    try:
        if sys.argv[1] == "compare":
            return compare(context, data["before"], data["after"])
        if sys.argv[1] == "owner":
            from unittest.mock import patch

            with patch("os.stat", different_owner), patch("os.lstat", different_link_owner):
                return checksum(context, data)
        return checksum(context, data)
    except Failure as error:
        return {"code": error.code}


print(json.dumps(invoke(globals()["context"])))

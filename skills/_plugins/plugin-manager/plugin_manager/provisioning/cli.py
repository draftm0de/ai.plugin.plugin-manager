"""JSON input and T02 diagnostics for provisioning commands."""

import json
import sys

from ..commands import diagnostic
from ..engine import Failure, Messages
from . import checksum, compare


def _request():
    try:
        return json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise Failure("checksum_input") from exc


def command(context, operation, args, machine):
    try:
        if args:
            raise Failure("invalid_invocation")
        data = _request()
        if operation == "checksum":
            result = checksum(context, data)
        elif isinstance(data, dict) and data.keys() <= {"before", "after"}:
            result = compare(context, data.get("before"), data.get("after"))
        else:
            raise Failure("checksum_input")
    except Failure as failure:
        messages = Messages(context)
        messages.catalog.default_action = operation
        return diagnostic(messages, failure, machine)
    print(json.dumps(result))
    return 0

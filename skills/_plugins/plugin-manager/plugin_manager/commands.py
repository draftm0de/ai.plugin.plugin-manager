"""The messages branch of the bundle launcher and uncaught script failures."""

import json
import sys

from .catalog import base
from .engine import Failure, Messages


def values_from(args):
    values = {}
    for pair in args:
        name, sep, value = pair.partition("=")
        if not sep or not name.isidentifier() or name in values or name == "self":
            raise Failure("invalid_invocation")
        values[name] = value
    return values


def rendered(messages, failure, skill):
    return {
        "code": failure.code,
        "facts": failure.facts,
        "message": messages.failure(failure, skill=skill),
    }


def diagnostic(messages, failure, machine):
    if machine:
        result = json.dumps({"code": failure.code, "facts": failure.facts}, default=str)
    else:
        result = base.failure_message(
            messages.catalog, failure, messages.language, messages.plugin, None
        )
    print(result, file=sys.stderr)
    return 2 if failure.code == "invalid_invocation" else 1


def script_failure(context, failure, machine):
    messages = Messages(context)
    try:
        data = rendered(messages, failure, None)
    except Failure as invalid:
        return diagnostic(messages, invalid, machine)
    print(json.dumps(data, default=str) if machine else data["message"], file=sys.stderr)
    return 1


def command(context, args, machine):
    messages = Messages(context)
    if args == ["validate"]:
        errors = messages.validate()
        print(json.dumps({"valid": not errors, "errors": errors}))
        return int(bool(errors))

    try:
        if len(args) < 2 or not args[1] or args[1].startswith("-"):
            raise Failure("invalid_invocation")
        operation, key, *pairs = args
        values = values_from(pairs)
        if operation == "text":
            text = messages.text(key, **values)
            data = {"text": text}
        elif operation == "question":
            data = messages.question(key, **values)
            text = data["question"]
        elif operation == "failure":
            if "code" in values:
                raise Failure("invalid_invocation")
            skill = values.pop("skill", None)
            data = rendered(messages, Failure(key, **values), skill)
            text = data["message"]
        else:
            raise Failure("invalid_invocation")
    except Failure as failure:
        return diagnostic(messages, failure, machine)
    print(json.dumps(data) if machine else text)
    return 0

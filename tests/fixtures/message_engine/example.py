"""A consumer exercising the Python API through the actual script command."""

import json
import sys

from plugin_manager import Context, Failure, Messages, Paths


def example(context):
    assert Paths.resolve(__file__) == context.paths
    messages = Messages(context)
    if sys.argv[1] == "raise":
        raise Failure("MISSING", path="map.svg")
    if sys.argv[1] == "validate":
        return messages.validate()
    other = Messages(Context.from_root(sys.argv[1], language="en"))
    failure = Failure("MISSING", path="map.svg")
    stop = Failure("STOP", path="map.svg", stopped=True)
    file = messages.text("labels.file", path="map.svg")
    another = other.text("labels.file", path="map.svg")
    return {
        "argv": sys.argv[1:],
        "language": context.language,
        "files": [file, another, messages.text("labels.file", path="map.svg")],
        "commands": messages.text("commands.LIST"),
        "owner": messages.question("owner"),
        "color": messages.question("color"),
        "missing": messages.failure(failure, skill="draw"),
        "stop": messages.failure(stop, skill="draw"),
        "facts": [[item.code, item.facts] for item in (failure, stop)],
        "errors": messages.validate(),
    }


print(json.dumps(example(globals()["context"])))

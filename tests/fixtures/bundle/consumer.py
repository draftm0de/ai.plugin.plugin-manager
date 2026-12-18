"""Real consumer run through the bundle, with no import setup."""

import json
import sys
from dataclasses import FrozenInstanceError, fields
from pathlib import Path

from plugin_manager import Context, Paths


def inspect(context):
    paths = Paths.resolve(__file__)
    root = paths.plugin_root
    assert paths == context.paths
    assert paths.skills == root / "skills"
    assert paths.bundle_root == paths.skills / "_plugins/plugin-manager"
    assert paths.shared == paths.skills / "_shared"
    assert paths.messages == paths.shared / "messages"
    assert paths.provisioning == paths.skills / "_provisioning"
    assert [field.name for field in fields(context)] == ["paths", "plugin_name", "language"]
    assert Context.resolve(language=context.language) == context
    assert Context.from_root(root, language=context.language) == context
    for instance, key in ((paths, "shared"), (context, "language")):
        try:
            setattr(instance, key, None)
        except FrozenInstanceError:
            continue
        raise AssertionError(key)
    if len(sys.argv) > 1:
        other = Context.from_root(Path(sys.argv[1]), language="fr")
        assert other.plugin_name == "second" and other.language == "fr"
        assert Context.resolve().language is None
        assert context.language == "de-AT" and context.plugin_name == "first"
        for invalid in (root / "skills", root.parent, root.parent / "invalid"):
            try:
                Context.from_root(invalid)
            except ValueError:
                pass
            else:
                raise AssertionError(invalid)
    return [context.plugin_name, str(root), str(paths.manifest), context.language, sys.argv[1:]]


print(json.dumps(inspect(globals()["context"])))

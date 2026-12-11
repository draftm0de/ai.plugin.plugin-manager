"""The context of the delivery tests: a copy of the real templates of this checkout, the real message texts and the real
plugin name, with the shared runtime modules bound to it.

Only a test whose subject is what these data deliver imports this module; a rule test uses `rule_context` of
tests/support/bound.py or its own invented parent."""

import functools
import shutil
import tempfile
from pathlib import Path

from tests.support import bound
from tests.support.bound import ROOT

COPY = tempfile.TemporaryDirectory(
    prefix="delivered parent "
)  # removed when the test process ends
DATA = Path(COPY.name).resolve()
shutil.copytree(
    ROOT / "skills/_shared/templates",
    DATA / "templates",
    ignore=shutil.ignore_patterns("__pycache__"),
)


def make_context(**parts):
    """The delivery context in which the given parts (data, plugin_root, texts, plugin) are replaced."""
    return bound.runtime_context.resolve(bound.ENTRY, **{"data": DATA, **parts})


CTX = make_context()
documentation = bound.bind("documentation", CTX)
licensing = bound.bind("licensing", CTX)
create = bound.bind("create", CTX)
said = functools.partial(bound.said, ctx=CTX)

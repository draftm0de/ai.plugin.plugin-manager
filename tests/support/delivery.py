"""The context of the delivery tests: a copy of the real parent data (manifests, templates) of this checkout, the real
message texts and the real plugin name, with the shared runtime modules bound to it.

Only a test whose subject is what these data deliver imports this module (docs/standards/testing.md, "Rules"); a rule
test uses `rule_context` of tests/support/bound.py or its own invented parent."""
import functools
from pathlib import Path
import shutil
import tempfile

from tests.support import bound
from tests.support.bound import Bound, ROOT  # noqa: F401  (Bound for the modules a test loads itself)

COPY = tempfile.TemporaryDirectory(prefix='delivered parent ')  # removed when the test process ends
DATA = Path(COPY.name).resolve()
for part in ('manifests', 'templates'):
    shutil.copytree(ROOT / 'skills/_shared' / part, DATA / part, ignore=shutil.ignore_patterns('__pycache__'))


def make_context(**parts):
    """The delivery context in which the given parts (data, manager_root, texts, plugin) are replaced."""
    return bound.runtime_context.resolve(bound.ENTRY, **{'data': DATA, **parts})


CTX = make_context()
workflows = bound.bind('workflows', CTX)
documentation = bound.bind('documentation', CTX)
plugin_audit = bound.bind('plugin_audit', CTX)
licensing = bound.bind('licensing', CTX)
verify = bound.bind('verify', CTX)
said = functools.partial(bound.said, ctx=CTX)

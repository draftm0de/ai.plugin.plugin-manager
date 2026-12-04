"""The shared runtime modules with the context of the Manager under test bound in.

Runtime functions take the context as a required keyword; tests call them through these modules, which pass the real data of
this checkout unless a test passes its own `ctx=`. Tests that need other data build a context with `make_context`."""
import functools
import importlib
import inspect
from pathlib import Path
import sys

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
SCRIPTS = ROOT / 'skills/_shared/scripts'
for folder in (SCRIPTS, ROOT / 'skills/setup/scripts'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import runtime_context  # noqa: E402

ENTRY = SCRIPTS / 'workflows.py'


def make_context(**parts):
    """A context of this checkout in which the given parts (data, manager_root, texts, plugin) are replaced."""
    return runtime_context.resolve(ENTRY, **parts)


CTX = make_context()


class Bound:
    """A module whose functions with a required keyword `ctx` or `context` get the given context unless the call passes one."""

    def __init__(self, module, ctx):
        self.wrapped, self.ctx = module, ctx

    def __getattr__(self, name):
        value = getattr(self.wrapped, name)
        if inspect.isfunction(value):
            for key in ('ctx', 'context'):
                parameter = inspect.signature(value).parameters.get(key)
                if parameter is not None and parameter.kind is parameter.KEYWORD_ONLY:
                    return functools.partial(value, **{key: self.ctx})
            parameter = inspect.signature(value).parameters.get('texts')  # a check that takes only the message texts of the context
            if parameter is not None and parameter.kind is parameter.KEYWORD_ONLY and parameter.default is parameter.empty:
                return functools.partial(value, texts=self.ctx.texts)
        return value


def bind(name, ctx=CTX):
    return Bound(importlib.import_module(name), ctx)


workflows = bind('workflows')
documentation = bind('documentation')
plugin_audit = bind('plugin_audit')
licensing = bind('licensing')
verify = bind('verify')


def said(error, language='en'):
    """The finished message a person would read for a failure (what the tests of wording compare)."""
    import messages_base
    failure = error if isinstance(error, messages_base.Failure) else messages_base.Failure('UNKNOWN')
    return messages_base.failure_message(CTX.texts, failure, language, CTX.plugin, 'setup')

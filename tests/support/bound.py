"""Calls of the shared runtime modules with a given context, and the context of the rule tests.

Runtime functions take the context as a required keyword; nothing here passes one by default. A rule test passes
`rule_context()`: an invented parent without templates, an invented plugin root and plugin name. Only the
message texts are those of this checkout: they are the wording a rule test compares with, not data of the parent. A
delivery test, whose subject is what the real parent data deliver, takes tests/support/delivery.py instead."""

import functools
import importlib
import inspect
import sys
import tempfile
from pathlib import Path

import runtime_context
from messages import base as messages

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SCRIPTS = ROOT / "skills/_shared/scripts"
SETUP_SCRIPTS = ROOT / "skills/setup/scripts"
for folder in (SCRIPTS, SETUP_SCRIPTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

ENTRY = SCRIPTS / "repo.py"
INVENTED = tempfile.TemporaryDirectory(
    prefix="invented parent "
)  # removed when the test process ends
PLUGIN = "fictional-manager"


def rule_context(**parts):
    """The context of a rule test; the given parts (data, plugin_root, texts, plugin) replace the invented ones."""
    base = Path(INVENTED.name).resolve()
    given = {
        "data": base / "data",
        "plugin_root": base / "manager",
        "plugin": PLUGIN,
        "texts": messages.Texts.of(
            ROOT / "skills", ROOT / "skills" / runtime_context.TEXTS
        ),
    }
    return runtime_context.resolve(ENTRY, **{**given, **parts})


class Bound:
    """A module whose functions with a required keyword `ctx` or `context` get the given context unless the call passes one."""

    def __init__(self, module, ctx):
        self.wrapped, self.ctx = module, ctx

    def __getattr__(self, name):
        value = getattr(self.wrapped, name)
        if inspect.isfunction(value):
            for key in ("ctx", "context"):
                parameter = inspect.signature(value).parameters.get(key)
                if parameter is not None and parameter.kind is parameter.KEYWORD_ONLY:
                    return functools.partial(value, **{key: self.ctx})
            parameter = inspect.signature(value).parameters.get(
                "texts"
            )  # a check that takes only the message texts of the context
            if (
                parameter is not None
                and parameter.kind is parameter.KEYWORD_ONLY
                and parameter.default is parameter.empty
            ):
                return functools.partial(value, texts=self.ctx.texts)
        return value


def bind(name, ctx):
    return Bound(importlib.import_module(name), ctx)


def said(error, language="en", *, ctx):
    """The finished message a person would read for a failure (what the tests of wording compare)."""
    failure = (
        error if isinstance(error, messages.Failure) else messages.Failure("UNKNOWN")
    )
    return messages.failure_message(ctx.texts, failure, language, ctx.plugin, "setup")

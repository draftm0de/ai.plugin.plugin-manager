"""Immutable data passed to an invocation."""

from dataclasses import dataclass

from . import paths


@dataclass(frozen=True, slots=True)
class Context:
    paths: paths.Paths
    plugin_name: str
    language: str | None = None

    @classmethod
    def resolve(cls, language=None):
        return cls(*paths.discover(__file__), language)

    @classmethod
    def from_root(cls, plugin_root, language=None):
        return cls(*paths.from_root(plugin_root), language)

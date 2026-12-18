"""Public interface of the embedded Plugin Manager."""

from .context import Context
from .paths import Paths

__all__ = ("Context", "Failure", "Messages", "Paths")


def __getattr__(name):
    # T01-only copies can load Context and Paths without the optional renderer.
    if name in ("Failure", "Messages"):
        from .engine import Failure, Messages

        return {"Failure": Failure, "Messages": Messages}[name]
    raise AttributeError(name)

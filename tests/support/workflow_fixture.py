"""A fictional marketplace and plugin, created the way `setup` creates them."""

import importlib.util
import subprocess
import tempfile
from pathlib import Path

from tests.support.delivery import CTX, create

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


def load(path, name):
    """A fresh instance of a script that is no package module."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WorkflowFixture:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.market = self.repo("market")
        create.new_marketplace(
            self.market,
            name="fictional-market",
            display_name="Fictional Market",
            owner="Fictional Publisher",
        )
        self.plugin = self.repo("new-plugin")

    def repo(self, name):
        path = self.root / name
        path.mkdir()
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        address = "https://github.com/example/" + name + ".git"
        subprocess.run(
            ["git", "-C", str(path), "remote", "add", "origin", address], check=True
        )
        return path

    def create(self, root=None):
        return create.new_plugin(
            root or self.plugin,
            name=(root or self.plugin).name,
            display_name="Fictional Plugin",
            description="Fictional acceptance capability",
            author="Fictional Publisher",
            skill="fictional-skill",
            skill_description="A fictional acceptance fixture.",
            marketplace=self.market,
        )


__all__ = ["CTX", "ROOT", "WorkflowFixture", "load"]

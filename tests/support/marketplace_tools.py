"""The marketplace tools as their entry files import them: their folder and that of the checks on the import path."""

import importlib
import sys

from tests.support.bound import ROOT

folder = str(ROOT / "skills/_shared/scripts/marketplace")
if folder not in sys.path:
    sys.path.append(folder)

local_plugins = importlib.import_module("local_plugins")
marketplace = importlib.import_module("marketplace")
plugin_payload = importlib.import_module("plugin_payload")

__all__ = ["local_plugins", "marketplace", "plugin_payload"]

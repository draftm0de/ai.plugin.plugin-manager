"""The marketplace tools as their entry files import them: their folder and that of the checks on the import path."""

import sys

from tests.support.bound import ROOT

folder = str(ROOT / "skills/_shared/scripts/marketplace")
if folder not in sys.path:
    sys.path.append(folder)

import local_plugins
import marketplace
import plugin_payload

__all__ = ["local_plugins", "marketplace", "plugin_payload"]

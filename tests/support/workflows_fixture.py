"""End-to-end creation/configuration using fictional repositories and isolated hosts."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from tests.support.plugin_fixture import materialize

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Makefile').is_file())
sys.path.insert(0, str(ROOT/'skills/_shared/scripts'))
from tests.support.delivery import workflows as flow
from tests.support.delivery import verify

from tests.support.workflow_fixture import WorkflowFixture

class IntegrationWorkflowTestsFixture(WorkflowFixture):
    pass

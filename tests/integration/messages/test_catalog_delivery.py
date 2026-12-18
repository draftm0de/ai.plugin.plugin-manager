"""Compare the same questions, failures and findings across the transition."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import setup_state
from messages import base

from tests.support.ensure_fixture import TOOLS_FOLDER
from tests.support.message_catalog import ROOT, single_catalog


class CatalogDeliveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def test_single_and_split_catalog_consumers_agree(self):
        split = base.Texts.of(ROOT / "skills")
        single = base.Texts(split.shipped, single_catalog(self.root))
        for language in ("de-AT", "en"):
            with self.subTest(language=language):
                self.assertEqual(
                    setup_state.questions(language, single, "example"),
                    setup_state.questions(language, split, "example"),
                )
                self.assertEqual(single.findings(language), split.findings(language))
                self.assertEqual(single.failures(language), split.failures(language))
                for code, facts in (
                    ("METADATA_STALE", {"files": "example.json"}),
                    ("no_origin", {"repo": "example"}),
                ):
                    failure = base.Failure(code, **facts)
                    self.assertEqual(
                        base.failure_message(single, failure, language, "example", "verify"),
                        base.failure_message(split, failure, language, "example", "verify"),
                    )

    def test_standalone_checks_receive_the_same_localized_remedy(self):
        target = self.root / "example"
        target.mkdir()
        (target / "plugin.json").write_text('{"name":"example","description":"Example"}')
        for variant in ("sync", "marketplace/sync"):
            tools = self.root / variant / "tools"
            shutil.copytree(ROOT / "skills/setup/templates" / variant / TOOLS_FOLDER, tools)
            for language in ("de", "en"):
                with self.subTest(variant=variant, language=language):
                    result = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            tools / "verify/metadata.py",
                            "check",
                            "--source",
                            target,
                            "--message-language",
                            language,
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                        cwd=self.root,
                    )
                    expected = base.render_failure(
                        base.Texts.of(ROOT / "skills"),
                        "METADATA_STALE",
                        language,
                        None,
                        "check",
                        files=".claude-plugin/plugin.json",
                    )
                    self.assertIn("make sync", expected)
                    self.assertEqual(
                        (1, "", expected + "\n"), (result.returncode, result.stdout, result.stderr)
                    )
                    self.assertFalse((target / ".claude-plugin").exists())

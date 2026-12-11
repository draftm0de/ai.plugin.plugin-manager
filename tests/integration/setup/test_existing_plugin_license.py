"""R6: a plugin that exists without a license gets the chosen one; fictional repositories only."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SCRIPT = ROOT / "skills/setup/scripts/create.py"
MIT = (
    "--license",
    "MIT",
    "--copyright-year",
    "2031",
    "--copyright-holder",
    "Fictional Holder",
)


class LicenseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.plugin = Path(temporary.name).resolve()
        for name in ("plugin.json", ".claude-plugin/plugin.json"):
            self.write(name, json.dumps({"name": "demo", "description": "Fictional."}))

    def write(self, relative, text):
        path = self.plugin / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def snapshot(self):
        return {str(p): p.read_bytes() for p in self.plugin.rglob("*") if p.is_file()}

    def run_license(self, *arguments):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPT),
                "license",
                "--root",
                str(self.plugin),
                *arguments,
            ]
            + ["--message-language", "en"],
            capture_output=True,
            text=True,
            check=False,
        )

    def refused(self, cause, *arguments):
        before = self.snapshot()
        result = self.run_license(*arguments)
        self.assertEqual((1, ""), (result.returncode, result.stdout), result.stderr)
        self.assertIn(cause, result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_mit_writes_the_file_the_identifier_and_the_record(self):
        result = self.run_license(*MIT)
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        self.assertIn(
            "Copyright (c) 2031 Fictional Holder", (self.plugin / "LICENSE").read_text()
        )
        for name in ("plugin.json", ".claude-plugin/plugin.json"):
            self.assertEqual(
                "MIT", json.loads((self.plugin / name).read_text())["license"], name
            )
        self.assertIn(
            "MIT", (self.plugin / ".plugins/plugin-manager/docs/license.md").read_text()
        )
        message = json.loads(result.stdout)["result_message"]
        for name in (
            "LICENSE",
            "plugin.json",
            ".plugins/plugin-manager/docs/license.md",
        ):
            self.assertIn(name, message)

    def test_another_license_is_copied_unchanged_from_the_given_file(self):
        self.write("given.txt", "Fictional license terms.\n")
        result = self.run_license(
            "--license",
            "Fictional-1.0",
            "--license-file",
            str(self.plugin / "given.txt"),
        )
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        self.assertEqual(
            "Fictional license terms.\n", (self.plugin / "LICENSE").read_text()
        )

    def test_a_record_the_plugin_already_has_stays(self):
        self.write(".plugins/plugin-manager/docs/license.md", "own\n")
        self.assertEqual(0, self.run_license(*MIT).returncode)
        self.assertEqual(
            "own\n",
            (self.plugin / ".plugins/plugin-manager/docs/license.md").read_text(),
        )

    def test_an_existing_license_is_never_replaced(self):
        self.write("LICENSE", "own terms\n")
        self.refused("does not match your choice", *MIT)

    def test_another_identifier_in_plugin_json_stops_before_anything_is_written(self):
        self.write("plugin.json", json.dumps({"name": "demo", "license": "Apache-2.0"}))
        self.refused("does not match your choice", *MIT)

    def test_mit_without_a_rights_holder_writes_nothing(self):
        self.refused("rights holder", "--license", "MIT", "--copyright-year", "2031")

    def test_a_deferred_decision_writes_nothing(self):
        self.refused("no license is chosen yet", "--license", "deferred")


if __name__ == "__main__":
    unittest.main()

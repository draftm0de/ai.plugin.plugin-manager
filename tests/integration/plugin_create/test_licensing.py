import json
import os
import subprocess
import sys
from unittest import TestCase

from tests.support.bound import SCRIPTS
from tests.support.workflow_fixture import WorkflowFixture, flow

"""Licensing acceptance using disposable, fictional repositories only."""


class LicensingTests(WorkflowFixture, TestCase):
    def create_license(self, **options):
        return flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Not the copyright holder",
            languages=["de", "en"],
            default_language="de",
            **options,
        )

    def snapshot(self):
        return {
            str(p): p.read_bytes()
            for root in (self.plugin, self.market)
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts
        }

    def test_mit_license_manifests_and_bilingual_docs(self):
        result = self.create_license(
            license="MIT", copyright_year="2026", copyright_holder="Fictional Rights Holder"
        )
        text = (self.plugin / "LICENSE").read_text()
        self.assertIn("Copyright (c) 2026 Fictional Rights Holder", text)
        self.assertIn("Permission is hereby granted, free of charge", text)
        self.assertIn('THE SOFTWARE IS PROVIDED "AS IS"', text)
        self.assertNotIn("Not the copyright holder", text)
        for name in ("plugin.json", ".claude-plugin/plugin.json"):
            self.assertEqual("MIT", json.loads((self.plugin / name).read_text())["license"])
        for name in ("README.md", "README.en.md"):
            text = (self.plugin / name).read_text()
            self.assertNotIn("license.md", text)  # no license line on the start page
            self.assertNotIn("Lizenz:", text)
            self.assertNotIn("License:", text)
            self.assertNotIn("separat zu klären", text)
            self.assertNotIn("Licensing must be resolved separately", text)
        self.assertIn("../LICENSE", (self.plugin / "docs/license.md").read_text())
        self.assertEqual("passed", result["checks"]["status"])
        self.assertEqual("implemented", result["checks"]["licensing"]["status"])
        self.assertTrue(result["checks"]["licensing"]["valid"])

    def test_explicit_deferral_is_persistent_and_has_no_license(self):
        result = self.create_license(license="deferred")
        self.assertFalse((self.plugin / "LICENSE").exists())
        self.assertNotIn("license", json.loads((self.plugin / "plugin.json").read_text()))
        self.assertNotIn(
            "vertagt", (self.plugin / "README.md").read_text()
        )  # no license line on the start page
        self.assertNotIn("deferred", (self.plugin / "README.en.md").read_text())
        self.assertIn("explicitly deferred", (self.plugin / "docs/license.md").read_text())
        self.assertEqual("deferred", result["checks"]["licensing"]["status"])

    def test_missing_decision_or_copyright_and_unsupported_template_do_not_write(self):
        for args in (
            {},
            {"license": "MIT"},
            {"license": "MIT", "copyright_year": "2026"},
            {"license": "Apache-2.0"},
            {"license": "MIT", "copyright_year": "today", "copyright_holder": "Fixture"},
        ):
            with self.subTest(args=args):
                before = self.snapshot()
                with self.assertRaises(ValueError):
                    self.create_license(**args)
                self.assertEqual(before, self.snapshot())

    def test_existing_conflicting_license_and_deferral_do_not_write(self):
        (self.plugin / "LICENSE").write_text("Fictional existing license, preserve exactly.\n")
        for args in (
            {"license": "deferred"},
            {"license": "MIT", "copyright_year": "2026", "copyright_holder": "Fixture"},
        ):
            before = self.snapshot()
            with self.assertRaises(ValueError):
                self.create_license(**args)
            self.assertEqual(before, self.snapshot())

    def test_explicit_complete_license_file_and_existing_license_are_preserved(self):
        original = b"Fictional acceptance license text. Not legal advice.\n"
        path = self.plugin / "LICENSE.md"
        path.write_bytes(original)
        result = self.create_license(license="LicenseRef-Fictional", license_file=path)
        self.assertEqual(original, path.read_bytes())
        self.assertFalse((self.plugin / "LICENSE").exists())
        self.assertEqual(
            "LicenseRef-Fictional", json.loads((self.plugin / "plugin.json").read_text())["license"]
        )
        self.assertEqual("LICENSE.md", result["checks"]["licensing"]["file"])
        self.assertEqual("passed", result["checks"]["status"])

    def test_complete_file_import_and_invalid_sources(self):
        path = self.root / "license.txt"
        path.write_text("Copyright <YEAR> <COPYRIGHT HOLDER>\n")
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.create_license(license="MIT", license_file=path)
        self.assertEqual(before, self.snapshot())
        path.write_text("Explicit fictional license text.\n")
        link = self.root / "linked.txt"
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            self.create_license(license="LicenseRef-Fictional", license_file=link)
        self.assertEqual(before, self.snapshot())
        result = self.create_license(license="LicenseRef-Fictional", license_file=path)
        self.assertEqual(path.read_bytes(), (self.plugin / "LICENSE").read_bytes())
        self.assertTrue(result["checks"]["licensing"]["valid"])

    def test_a_license_file_that_is_no_utf8_text_stops_with_its_code_before_any_write(self):  # R6
        path = self.root / "license.txt"
        before = self.snapshot()
        for content in (b"Fictional license \xff\xfe text\n", b"\xc3\x28 broken"):
            path.write_bytes(content)
            with self.assertRaises(ValueError) as caught:
                self.create_license(license="LicenseRef-Fictional", license_file=path)
            self.assertEqual("license_file_unusable", caught.exception.code)
            self.assertEqual(before, self.snapshot())
        path.write_text("Explicit fictional license text.\n")
        path.chmod(0)
        try:
            if not os.access(path, os.R_OK):  # not for a user who may read everything
                with self.assertRaises(ValueError) as caught:
                    self.create_license(license="LicenseRef-Fictional", license_file=path)
                self.assertEqual("license_file_unusable", caught.exception.code)
                self.assertEqual(before, self.snapshot())
        finally:
            path.chmod(0o644)

    def test_skeleton_receives_license_and_complete_doc_links(self):
        result = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fixture",
            description="Fictional source",
            author="Fixture",
            languages=["en"],
            license="MIT",
            copyright_year="2026",
            copyright_holder="Fictional Holder",
        )
        self.assertTrue((self.plugin / "LICENSE").is_file())
        self.assertNotIn("MIT", (self.plugin / "README.md").read_text())
        self.assertIn("MIT", (self.plugin / "docs/license.md").read_text())
        self.assertTrue(result["checks"]["licensing"]["valid"])
        self.assertTrue(result["checks"]["documentation"]["valid"])

    def test_cli_accepts_explicit_mit_inputs(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "workflows.py"),
                "create",
                "--kind",
                "plugin",
                "--root",
                str(self.plugin),
                "--marketplace",
                str(self.market),
                "--skeleton",
                "--name",
                "new-plugin",
                "--display-name",
                "Fixture",
                "--author",
                "Fixture",
                "--languages",
                "en",
                "--license",
                "MIT",
                "--copyright-year",
                "2026",
                "--copyright-holder",
                "Fictional Holder",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("implemented", json.loads(result.stdout)["checks"]["licensing"]["status"])

    def test_checks_detect_changed_license_metadata_and_decision(self):
        from tests.support.delivery import licensing as _licensing

        plan = _licensing.plan
        decision = plan(self.plugin, "MIT", None, "2026", "Fictional Holder")
        self.create_license(
            license="MIT", copyright_year="2026", copyright_holder="Fictional Holder"
        )
        for relative, replacement in (
            ("LICENSE", "changed"),
            ("docs/license.md", "# Missing decision"),
            ("plugin.json", "{}"),
        ):
            path = self.plugin / relative
            original = path.read_bytes()
            path.write_text(replacement)
            report = flow.creation_checks(self.plugin, self.market, decision)
            self.assertEqual("needs_attention", report["status"])
            self.assertFalse(report["licensing"]["valid"])
            path.write_bytes(original)

    def test_checks_tell_a_deferred_decision_from_an_inconsistent_one(self):  # R6
        from tests.support.delivery import licensing as _licensing

        plan = _licensing.plan
        decision = plan(self.plugin, "deferred", None, None, None)
        self.create_license(license="deferred")
        report = flow.creation_checks(self.plugin, self.market, decision)
        self.assertEqual("deferred", report["licensing"]["status"])
        self.assertTrue(report["licensing"]["valid"])
        (self.plugin / "LICENSE").write_text("Fictional license added after the deferral.\n")
        report = flow.creation_checks(self.plugin, self.market, decision)
        self.assertEqual("needs_attention", report["status"])
        self.assertFalse(report["licensing"]["valid"])
        license_found = report["licensing"]["errors"]
        self.assertEqual(1, len(license_found))
        (self.plugin / "LICENSE").unlink()
        (self.plugin / "docs/license.md").unlink()
        report = flow.creation_checks(self.plugin, self.market, decision)
        self.assertFalse(report["licensing"]["valid"])
        page_missing = report["licensing"]["errors"]
        self.assertEqual(1, len(page_missing))
        self.assertNotEqual(
            license_found, page_missing
        )  # the two inconsistent states are worded apart

    def test_an_existing_readme_is_preserved_and_needs_no_license_line(self):
        original = "# User prose\n"
        (self.plugin / "README.md").write_text(original)
        result = self.create_license(
            license="MIT", copyright_year="2026", copyright_holder="Fictional Holder"
        )
        self.assertEqual(original, (self.plugin / "README.md").read_text())
        self.assertTrue(result["checks"]["licensing"]["valid"])
        self.assertTrue((self.plugin / "LICENSE").is_file())

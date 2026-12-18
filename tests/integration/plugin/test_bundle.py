"""Exercise the real launcher, imported package, consumer scripts and legacy preview."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support.bundle import ROOT, launch, plugin, previous_marker
from tests.support.ensure_fixture import FOLDER, TOOLS_FOLDER


class BundleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name).resolve()
        (self.cwd / "plugin.json").write_text('{"name":"outer"}')
        self.root = self.cwd / "first"
        self.bundle = plugin(self.root)
        self.consumer = ROOT / "tests/fixtures/bundle/consumer.py"
        shutil.copyfile(self.consumer, self.root / "example.py")

    def test_scripts_share_the_invocation_without_optional_folders(self):
        second = self.cwd / "second"
        second_bundle = plugin(second)
        shutil.copyfile(self.consumer, second / "example.py")
        result = launch(second_bundle, self.cwd, "script", "example.py")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(["second", str(second)], json.loads(result.stdout)[:2])
        invalid = self.cwd / "invalid"
        plugin(invalid)
        (invalid / "plugin.json").write_text("{}")
        deep = self.root / "skills/example/scripts/main.py"
        deep.parent.mkdir(parents=True)
        shutil.copyfile(self.consumer, deep)
        args = [str(second), "--json", "a b"]
        before = set(self.root.rglob("*"))
        for path in ("example.py", deep.relative_to(self.root)):
            result = launch(self.bundle, self.cwd, "--language", "de-AT", "script", path, *args)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(
                ["first", str(self.root), str(self.root / "plugin.json"), "de-AT", args],
                json.loads(result.stdout),
            )
        self.assertEqual(before, set(self.root.rglob("*")))

    def test_nearest_manifest_and_precedence(self):
        (self.root / "plugin.json").unlink()
        variants = ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json")
        for group in [(p,) for p in variants] + [variants, variants[1:]]:
            for relative in group:
                manifest = self.root / relative
                manifest.parent.mkdir(exist_ok=True)
                manifest.write_text(json.dumps({"name": manifest.parent.name}))
            expected = self.root / group[0]
            result = launch(self.bundle, self.cwd, "script", "example.py")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(
                [expected.parent.name, str(self.root), str(expected), None, []],
                json.loads(result.stdout),
            )
            for relative in group:
                (self.root / relative).unlink()

    def test_no_fallback_to_secondary_manifest_or_enclosing_checkout(self):
        preferred = self.root / "plugin.json"
        secondary = self.root / ".claude-plugin/plugin.json"
        secondary.parent.mkdir()
        secondary.write_text('{"name":"secondary"}')
        for data in ("{", "{}", '{"name":"  "}', "[]"):
            preferred.write_text(data)
            self.assert_refusal()
        preferred.unlink()
        secondary.unlink()
        self.assert_refusal()
        moved = self.root / "wrong"
        self.bundle.rename(moved)
        preferred.write_text('{"name":"first"}')
        self.bundle = moved
        self.assert_refusal()

    def assert_refusal(self):
        result = launch(self.bundle, self.cwd, "--json", "script", "example.py")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        code = json.loads(result.stderr)["code"]
        self.assertNotEqual("script_error", code)
        return code

    def test_provider_and_consumer_identity(self):
        provider = ROOT / self.bundle.relative_to(self.root)
        marker = json.loads((provider / "bundle.json").read_bytes())
        self.assertEqual({"schema": 1, "name": "plugin-manager"}, marker)
        self.assertIs(type(marker["schema"]), int)
        for bundle, script, name, root in (
            (provider, self.consumer.relative_to(ROOT), "plugin-manager", ROOT),
            (self.bundle, "example.py", "first", self.root),
        ):
            result = launch(bundle, self.cwd, "script", script)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([name, str(root)], json.loads(result.stdout)[:2])

    def test_metadata_is_read_only_and_checked(self):
        marker = self.bundle / "bundle.json"
        previous_marker(self.bundle)
        old = json.loads(marker.read_bytes())
        identity = {"schema": 1, "name": "plugin-manager"}
        outside = self.cwd / "outside"
        outside.mkdir()
        variants = (
            old,
            identity | {"version": "2.10.3", "checksum": "sha256:" + "ab" * 32},
            identity,
            identity | {"version": old["version"]},
            identity | {"checksum": old["checksum"]},
            identity | {"version": "1.2", "checksum": "abc"},
            identity | {"version": None, "checksum": [], "extra": {"schema": 2}},
        )
        large = b'{"schema":1,"name":"plugin-manager","extra":' + b"9" * 5000 + b"}"
        for payload in (large, *(json.dumps(data).encode() for data in variants)):
            with self.subTest(payload=payload):
                marker.write_bytes(payload)
                os.utime(marker, (100000, 100000))
                stamp = marker.stat().st_mtime_ns
                result = launch(self.bundle, outside, "script", "example.py")
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual(
                    ["first", str(self.root), str(self.root / "plugin.json"), None, []],
                    json.loads(result.stdout),
                )
                self.assertEqual(payload, marker.read_bytes())
                self.assertEqual(stamp, marker.stat().st_mtime_ns)

    def test_invalid_markers_stop_before_dispatch(self):
        marker = self.bundle / "bundle.json"
        (self.root / "example.py").write_text("from pathlib import Path\nPath('ran').touch()")
        identity = {"schema": 1, "name": "plugin-manager"}
        invalid = [
            [],
            {"schema": 1},
            {"name": "plugin-manager"},
            identity | {"name": ""},
            identity | {"name": "first"},
            *(identity | {"extra": float(value)} for value in ("NaN", "Infinity", "-Infinity")),
            *(identity | {"schema": value} for value in (True, "1", 1.0, 2)),
        ]
        for payload in (b"{", b"\xff", *(json.dumps(data).encode() for data in invalid)):
            with self.subTest(payload=payload):
                marker.write_bytes(payload)
                os.utime(marker, (100000, 100000))
                stamp = marker.stat().st_mtime_ns
                self.assertEqual("invalid_bundle", self.assert_refusal())
                self.assertEqual(payload, marker.read_bytes())
                self.assertEqual(stamp, marker.stat().st_mtime_ns)
        marker.write_text(json.dumps(identity))
        mode = marker.stat().st_mode
        marker.chmod(0)
        try:
            if not os.access(marker, os.R_OK):
                self.assertEqual("invalid_bundle", self.assert_refusal())
        finally:
            marker.chmod(mode)
        self.assertEqual(json.dumps(identity), marker.read_text())
        marker.unlink()
        self.assertEqual("invalid_bundle", self.assert_refusal())
        self.assertFalse(marker.exists())
        external = self.cwd / "external.json"
        external.write_text(json.dumps(identity))
        marker.symlink_to(external)
        self.assertEqual("invalid_bundle", self.assert_refusal())
        self.assertEqual(external, marker.readlink())
        self.assertEqual(json.dumps(identity), external.read_text())
        self.assertFalse((self.cwd / "ran").exists())

    def test_invalid_invocations_do_not_run_external_scripts(self):
        outside = self.cwd / "outside.py"
        outside.write_text("from pathlib import Path\nPath('ran').touch()")
        (self.root / "link.py").symlink_to(outside)
        for args in (
            [],
            ["version"],
            ["script"],
            ["script", outside],
            ["script", "../outside.py"],
            ["script", "link.py"],
        ):
            result = launch(self.bundle, self.cwd, "--json", *args)
            self.assertEqual(2, result.returncode, result.stderr)
            self.assertIn("code", json.loads(result.stderr))
            self.assertFalse((self.cwd / "ran").exists())
        help_result = launch(self.bundle, self.cwd, "--help")
        self.assertEqual(0, help_result.returncode)
        self.assertIn("script PATH", help_result.stdout)

    def test_alias_above_plugin_and_symlinked_bundle(self):
        alias = self.cwd / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        result = launch(
            alias / self.bundle.relative_to(self.root), self.cwd, "script", "example.py"
        )
        self.assertEqual(0, result.returncode, result.stderr)
        other = plugin(self.cwd / "second")
        self.bundle.rename(self.root / "saved")
        self.bundle.symlink_to(other, target_is_directory=True)
        self.assert_refusal()

    def test_localized_help(self):
        plugin(self.root, legacy=True)
        shutil.copytree(
            ROOT / "skills/_shared/messages/plugin", self.root / "skills/_shared/messages/plugin"
        )
        for tag, word in (("de-AT", "Startet"), ("en", "Run"), ("fr", "Run")):
            result = launch(self.bundle, self.cwd, "--language", tag, "--json", "--help")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertTrue(json.loads(result.stdout)["usage"].startswith(word))

    def test_legacy_preview_and_copied_tool(self):
        plugin(self.root, legacy=True)
        target = self.cwd / "target"
        target.mkdir()
        templates = self.root / "skills/demo/templates/seed"
        templates.mkdir(parents=True)
        (self.root / "skills/demo/SKILL.md").write_text("# Demo")
        (templates / "example").write_text("content")
        relative = FOLDER + "/ensure.py"
        args = ["--skill", "demo", "--target", str(target)]
        direct = subprocess.run(
            [sys.executable, "-B", self.root / relative, *args],
            check=False,
            cwd=self.cwd,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, direct.returncode, direct.stderr)
        self.assertEqual("create example\n", direct.stdout)
        self.assertEqual([], list(target.iterdir()))
        (self.root / FOLDER / "messages.py").write_text("raise AssertionError")
        via = launch(self.bundle, self.cwd, "script", relative, *args)
        self.assertEqual(
            (direct.returncode, direct.stdout, direct.stderr),
            (via.returncode, via.stdout, via.stderr),
        )
        self.assertEqual([], list(target.iterdir()))
        tools = self.cwd / "tools"
        shutil.copytree(ROOT / "skills/setup/templates/sync" / TOOLS_FOLDER, tools)
        manifest = '{"name":"example","description":"Example"}'
        (target / "plugin.json").write_text(manifest)
        (target / ".claude-plugin").mkdir()
        (target / ".claude-plugin/plugin.json").write_text(manifest)
        result = subprocess.run(
            [sys.executable, "-B", tools / "verify/metadata.py", "check", "--source", target],
            check=False,
            cwd=self.cwd,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])

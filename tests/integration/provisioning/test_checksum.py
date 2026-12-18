"""Read-only Python and CLI checks over isolated resolved selections."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from tests.support.bundle import previous_marker
from tests.support.provisioning import entry, excluded, portable, snapshot


class ChecksumTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name).resolve()
        self.root = self.cwd / "ink"
        self.launcher = portable(self.root)

    def invoke(self, data, *args, status=0, launcher=None):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(launcher or self.launcher), *args],
            input=json.dumps(data, ensure_ascii=False).encode(),
            cwd=self.cwd,
            capture_output=True,
            check=False,
        )
        self.assertEqual(status, result.returncode, result)
        self.assertFalse(result.stdout if status else result.stderr, result)
        return (result.stderr if status else result.stdout).decode()

    def both(self, operation, data, launcher=None):
        cli = self.invoke(data, "--json", operation, launcher=launcher)
        api = self.invoke(data, "script", "consumer.py", operation, launcher=launcher)
        self.assertEqual(json.loads(cli), json.loads(api))
        return json.loads(cli)

    def comparison(self, before, after, *, added=(), removed=(), changed=()):
        expected = {
            "available": True,
            "equal": not (added or removed or changed),
            "added": list(added),
            "removed": list(removed),
            "changed": list(changed),
        }
        self.assertEqual(expected, self.both("compare", {"before": before, "after": after}))

    def test_same_payload_with_both_markers(self):
        self.cwd = self.cwd / "outside"
        self.cwd.mkdir()
        (self.root / "payload").write_bytes(b"abc")
        entries = [entry("payload")]
        pair = {"before": entries, "after": [entry("payload", executable=True)]}
        checksum = self.both("checksum", entries)
        comparison = self.both("compare", pair)
        self.assertEqual(sha256(b"abc").hexdigest(), checksum["entries"][0]["digest"])
        self.assertEqual(["payload"], comparison["changed"])
        previous_marker(self.launcher.parent)
        self.assertEqual(checksum, self.both("checksum", entries))
        self.assertEqual(comparison, self.both("compare", pair))

    def test_wire_format_and_independence_from_location_and_metadata(self):
        other = self.cwd / "paper"
        launcher = portable(other)
        for root, mode, time in ((self.root, 0o600, 100000), (other, 0o755, 200000)):
            source = root / "script.py"
            source.write_bytes(b"abc")
            source.chmod(mode)
            os.utime(source, (time, time))
        (other / ".git").mkdir()
        (other / ".git/index").write_bytes(b"index")
        entries = [
            entry("script.py", target="ä/a"),
            entry("script.py", target="A", executable=True),
        ]
        digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        wire = (
            f'[{{"digest":"{digest}","executable":true,"target":"A","type":"file"}},'
            f'{{"digest":"{digest}","executable":false,"target":"ä/a","type":"file"}}]'
        )
        expected = {"entries": json.loads(wire), "digest": sha256(wire.encode()).hexdigest()}
        before = snapshot(self.cwd)
        self.assertEqual(expected, self.both("checksum", entries))
        self.assertEqual(expected, self.both("checksum", entries[::-1], launcher))
        owner = self.invoke(entries, "script", "consumer.py", "owner")
        self.assertEqual(expected, json.loads(owner))
        self.assertEqual(before, snapshot(self.cwd))
        first, second = entries
        self.comparison(entries, [dict(first, executable=False), second])
        for change in ({"target": "ä/A"}, {"type": "section"}, {"executable": True}):
            variant = [first | change, second]
            self.assertNotEqual(expected["digest"], self.both("checksum", variant)["digest"])
        self.assertNotEqual(expected["digest"], self.both("checksum", [first])["digest"])

    def test_normalization_and_binary_comparison(self):
        before, after, changed = [], [], []
        expected = {}
        for index, (original, normalized) in enumerate(
            (
                (b"a\r\n", b"a\n"),
                (b"a\r", b"a\r"),
                (b"\xef\xbb\xbfa\n", b"\xef\xbb\xbfa\n"),
                (b"a \n", b"a \n"),
                (b"a#b\n", b"a#b\n"),
                (b"a", b"a"),
                (b"a\r\n\xff", b"a\r\n\xff"),
                (b"a\r\n\0", b"a\r\n\0"),
            )
        ):
            target = str(index)
            (self.root / target).write_bytes(original)
            reference = normalized.replace(b"\r\n", b"\n") if index >= 6 else b"a\n"
            (self.root / f"ref{index}").write_bytes(reference)
            before.append(entry(target))
            after.append(entry(f"ref{index}", target=target))
            expected[target] = sha256(normalized).hexdigest()
            if index:
                changed.append(target)
        prior = snapshot(self.root)
        actual = self.both("checksum", before)
        self.assertEqual(expected, {row["target"]: row["digest"] for row in actual["entries"]})
        self.comparison(before, after, changed=changed)
        self.assertEqual(prior, snapshot(self.root))

    def test_exclusions_depend_on_role_and_kind(self):
        names = [".git", "__pycache__", "installed.json"]
        for name in names:
            (self.root / name).write_bytes(b"ordinary file")
        entries = [entry(name) for name in names]
        bundle = {"target": "tools.pyc", "type": "bundle", "entries": entries}
        result = self.both("checksum", [*entries, bundle])
        self.assertEqual([*names, "tools.pyc"], [row["target"] for row in result["entries"]])
        self.assertEqual(self.both("checksum", entries)["digest"], result["entries"][-1]["digest"])

    def test_selections_and_exclusions(self):
        (self.root / "ok").write_bytes(b"control")
        (self.root / "new").write_bytes(b"modified")
        (self.root / "market").write_bytes(b"market")
        (self.root / "part").write_bytes(b"managed")
        (self.root / "README").write_bytes(b"local\nmanaged")
        bundle = [entry("ok", executable=True)]
        nested = {"target": "tools", "type": "bundle", "entries": bundle}
        default = [nested, entry("part", type="section", target="README")]
        market = [entry("market"), nested]
        total = [*default, entry("market")]
        variants = [bundle, default, market, total]
        clean = [self.both("checksum", items) for items in variants]
        self.assertEqual(clean[0]["digest"], clean[1]["entries"][1]["digest"])
        self.assertEqual(sha256(b"managed").hexdigest(), clean[1]["entries"][0]["digest"])
        (self.root / "README").write_bytes(b"managed\nunrelated")
        for content in (b"added", b"changed"):
            extras = excluded(self.root, content)
            for items, expected in zip(variants, clean, strict=True):
                noisy = [
                    dict(item, entries=bundle + extras) if item == nested else item
                    for item in items
                ] + extras
                self.assertEqual(expected, self.both("checksum", noisy))
                self.comparison(items, noisy)
                self.comparison(noisy, items)
        (self.root / "market").write_bytes(b"modified")
        before_control = [self.both("checksum", items) for items in variants]
        for items, original, current in zip(variants, clean, before_control, strict=True):
            self.assertEqual(entry("market") in items, original["digest"] != current["digest"])
        updated = [dict(bundle[0], source="new")]
        for items in variants:
            replacement = [
                dict(item, entries=updated) if item == nested else item for item in items
            ]
            if items == bundle:
                self.comparison(items, updated, changed=["ok"])
            else:
                self.comparison(items, replacement, changed=["tools"])
        self.comparison([nested], [dict(nested, entries=[entry("ok")])], changed=["tools"])
        self.comparison(default, market, added=["market"], removed=["README"])
        (self.root / "ok").write_bytes(b"modified")
        for items, original in zip(variants, before_control, strict=True):
            current = self.both("checksum", items)
            self.assertNotEqual(original["digest"], current["digest"])
            self.assertNotEqual(original["entries"][-1]["digest"], current["entries"][-1]["digest"])

    def test_hashes_and_missing_evidence(self):
        for before, after, expected in (
            ("a" * 64, "a" * 64, {"available": True, "equal": True}),
            ("b" * 64, "a" * 64, {"available": True, "equal": False}),
            (None, [], {"available": False}),
            ("a" * 64, None, {"available": False}),
        ):
            self.assertEqual(expected, self.both("compare", {"before": before, "after": after}))

    def test_boundaries_and_localized_diagnostics(self):
        (self.root / "inside").symlink_to("plugin.json")
        (self.root / "escape").symlink_to(self.cwd, target_is_directory=True)
        (self.cwd / "outside").write_bytes(b"private")
        prior = snapshot(self.cwd)
        for path, code in (
            ("inside", "checksum_source"),
            ("escape/outside", "checksum_source"),
            ("missing", "checksum_source"),
            ("../outside", "checksum_input"),
        ):
            data = [entry(path, target="file")]
            api = self.invoke(data, "script", "consumer.py", "checksum")
            self.assertEqual({"code": code}, json.loads(api))
            cli = self.invoke(data, "--json", "checksum", status=1)
            self.assertEqual(code, json.loads(cli)["code"])
        for lang, phrase in (("en", "Nothing was changed."), ("de", "Es wurde nichts geändert.")):
            text = self.invoke([entry("missing")], "--language", lang, "checksum", status=1)
            self.assertEqual(1, text.count(phrase), text)
            self.assertEqual(1, text.count("missing"), text)
        invalid = self.invoke([], "--json", "compare", "extra", status=2)
        self.assertEqual("invalid_invocation", json.loads(invalid)["code"])
        self.assertEqual(prior, snapshot(self.cwd))

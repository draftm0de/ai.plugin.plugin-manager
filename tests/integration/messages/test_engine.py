"""Portable acceptance through isolated Python processes and foreign plugin catalogs."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support.bundle import launch, previous_marker
from tests.support.message_engine import CATALOG, consumer


class EngineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.cwd = base / "outside"
        self.cwd.mkdir()
        self.root = base / "ink"
        self.bundle = consumer(self.root)
        self.other = base / "paper"
        self.second = consumer(self.other, {"en": "Page {path}", "de": "Seite {path}"})

    def invoke(self, *args, status=0, diagnostic=False, bundle=None):
        result = launch(bundle or self.bundle, self.cwd, *args)
        self.assertEqual(status, result.returncode, result)
        self.assertEqual("", result.stdout if diagnostic else result.stderr, result)
        return result.stderr if diagnostic else result.stdout

    def command(self, language, *args, **options):
        return json.loads(
            self.invoke("--language", language, "--json", "messages", *args, **options)
        )

    def example(self, tag):
        args = [str(self.other), "--json", "a b"]
        data = json.loads(self.invoke("--language", tag, "script", "example.py", *args))
        self.assertEqual(args, data["argv"])
        self.assertEqual(tag, data["language"])
        return data

    def test_messages_with_both_markers(self):
        args = ("de", "text", "labels.file", "path=map.svg")
        api = self.example("de")
        cli = self.command(*args)
        self.assertEqual({"text": "Zeichnung map.svg"}, cli)
        self.assertEqual(cli["text"], api["files"][0])
        previous_marker(self.bundle)
        self.assertEqual(api, self.example("de"))
        self.assertEqual(cli, self.command(*args))

    def test_isolation_and_questions(self):
        before = set(self.cwd.parent.rglob("*"))
        for lang, first, second in (("de", "Zeichnung", "Seite"), ("en", "Drawing", "Page")):
            data = self.example(lang)
            self.assertEqual([], data["errors"])
            expected = first + " map.svg"
            self.assertEqual([expected, "Page map.svg", expected], data["files"])
            for bundle, label in ((self.bundle, first), (self.second, second)):
                self.assertEqual(
                    {"text": label + " map.svg"},
                    self.command(lang, "text", "labels.file", "path=map.svg", bundle=bundle),
                )
            self.assertEqual("ls -a\npwd", data["commands"])
            self.assertEqual(
                {"text": data["commands"]}, self.command(lang, "text", "commands.LIST")
            )
            entries = json.loads((self.root / CATALOG / f"{lang}.json").read_text())["questions"]
            for key, entry in entries.items():
                entry["question"] = entry["question"].replace("{plugin}", "ink")
                self.assertEqual(entry, data[key])
                self.assertEqual(entry, self.command(lang, "question", key))
        self.assertEqual(before, set(self.cwd.parent.rglob("*")))

    def test_failures_and_stops(self):
        for lang, failed, stopped, status in (
            ("en", "could not be completed", "was stopped", "Nothing was changed."),
            (
                "de",
                "konnte nicht abgeschlossen werden",
                "wurde abgebrochen",
                "Es wurde nichts geändert.",
            ),
        ):
            data = self.example(lang)
            entries = json.loads((self.root / CATALOG / f"{lang}.json").read_text())["failures"]
            self.assertEqual(
                [["MISSING", {"path": "map.svg"}], ["STOP", {"path": "map.svg", "stopped": True}]],
                data["facts"],
            )
            for code, action in (("MISSING", failed), ("STOP", stopped)):
                message = data[code.lower()]
                entry = entries[code]
                for part in (
                    entry["cause"].format(path="map.svg"),
                    "map.svg",
                    entry["fix"],
                    action,
                    status,
                ):
                    self.assertEqual(1, message.count(part), message)
                facts = {"path": "map.svg"}
                if code == "STOP":
                    facts["stopped"] = "true"
                args = ["failure", code, "skill=draw", *(f"{k}={v}" for k, v in facts.items())]
                self.assertEqual(message + "\n", self.invoke("--language", lang, "messages", *args))
                self.assertEqual(
                    {"code": code, "facts": facts, "message": message}, self.command(lang, *args)
                )
            raised = json.loads(
                self.invoke(
                    "--language",
                    lang,
                    "--json",
                    "script",
                    "example.py",
                    "raise",
                    status=1,
                    diagnostic=True,
                )
            )
            self.assertEqual("MISSING", raised["code"])
            self.assertEqual({"path": "map.svg"}, raised["facts"])
            self.assertEqual(1, raised["message"].count(entries["MISSING"]["fix"]))

            self.assertNotIn("ink:messages", raised["message"])
            self.assertIn("messages", raised["message"])
            invalid = self.invoke(
                "--language", lang, "messages", "text", "labels.file", status=1, diagnostic=True
            )
            self.assertNotIn("ink:messages", invalid)
            self.assertIn("path", invalid)

    def test_direct_and_legacy_imports_share_failure(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                (
                    "import sys; sys.path.insert(0, sys.argv[1]); "
                    "from plugin_manager import Failure; from messages import base; "
                    "print(Failure is base.Failure)"
                ),
                str(self.bundle),
            ],
            check=False,
            cwd=self.cwd,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("True", result.stdout.strip())

    def test_validation(self):
        self.assertEqual({"valid": True, "errors": []}, self.command("en", "validate"))
        path = self.root / CATALOG / "de.json"
        original = json.loads(path.read_text())
        for expected, replacement in (
            ("key_mismatch", {}),
            ("placeholder_mismatch", {"file": "Datei {name}"}),
            ("missing_language", None),
        ):
            if replacement is None:
                path.unlink()
            else:
                path.write_text(json.dumps({**original, "labels": replacement}))
            errors = json.loads(self.invoke("--language", "en", "script", "example.py", "validate"))
            self.assertIn(expected, [item["code"] for item in errors])
            self.assertEqual(
                {"valid": False, "errors": errors}, self.command("en", "validate", status=1)
            )

    def test_reject_catalog_link_to_other_plugin(self):
        path = self.root / CATALOG / "de.json"
        path.unlink()
        path.symlink_to(self.other / CATALOG / "de.json")
        result = self.command(
            "de", "text", "labels.file", "path=map.svg", status=1, diagnostic=True
        )
        self.assertEqual("invalid_catalog", result["code"])
        errors = self.command("en", "validate", status=1)["errors"]
        self.assertIn("invalid_catalog", [item["code"] for item in errors])

    def test_diagnostics(self):
        for status, code, args in (
            (1, "unknown_key", ["text", "labels.unknown"]),
            (1, "missing_value", ["text", "labels.file"]),
            (1, "missing_value", ["failure", "MISSING"]),
            (2, "invalid_invocation", ["question"]),
            (2, "invalid_invocation", ["validate", "unexpected"]),
        ):
            result = self.command("de", *args, status=status, diagnostic=True)
            self.assertEqual(code, result["code"])

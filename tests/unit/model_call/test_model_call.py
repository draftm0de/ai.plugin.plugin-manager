"""R59: the one place that starts a model builds safeguarded calls. No test here starts a host or a model."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
MODULE = ROOT / "tests/behavior/model_call.py"
spec = importlib.util.spec_from_file_location("managed_model_call", MODULE)
model_call = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model_call)


class FakeHost:
    """Stands in for the host process and records what it was given."""

    def __init__(self, stdout=""):
        self.calls, self.stdout = [], stdout

    def __call__(self, args, text, cwd, timeout, env=None):
        if args[1:] == ["--version"]:
            return {"code": 0, "stdout": "2.1.332 (Claude Code)", "stderr": ""}
        self.calls.append(
            {
                "args": args,
                "text": text,
                "cwd": Path(cwd),
                "env": env,
                "files": sorted(p.name for p in Path(cwd).iterdir()),
            }
        )
        return {"code": 0, "stdout": self.stdout, "stderr": ""}


def option(args, name):
    return args[args.index(name) + 1]


class WithoutTools(unittest.TestCase):
    def test_the_call_has_no_tools_no_stored_session_and_an_empty_folder(self):
        for cli in model_call.CLIS:
            host = FakeHost()
            with mock.patch.object(model_call, "_run", host):
                model_call.ask(cli, "invented prompt")
            call = host.calls[0]
            self.assertEqual(("invented prompt", []), (call["text"], call["files"]))
            self.assertFalse(call["cwd"].exists())
            args = call["args"]
            self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", args)
            if cli == "claude":
                self.assertEqual("", option(args, "--tools"))
                for flag in (
                    "--safe-mode",
                    "--restricted",
                    "--strict-mcp-config",
                    "--no-session-persistence",
                ):
                    self.assertIn(flag, args)
            else:
                for flag in (
                    "--ignore-user-config",
                    "--ephemeral",
                    "read-only",
                    "shell_tool",
                ):
                    self.assertIn(flag, args)

    def test_a_call_with_a_schema_still_runs_in_an_empty_folder_and_the_schema_lies_outside_it(
        self,
    ):
        schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
        for cli in model_call.CLIS:
            host = FakeHost()
            with mock.patch.object(model_call, "_run", host):
                model_call.ask(cli, "invented prompt", schema)
            call = host.calls[0]
            self.assertEqual([], call["files"])
            if cli == "codex":
                schema_path = Path(option(call["args"], "--output-schema"))
                self.assertNotEqual(call["cwd"], schema_path.parent)
                self.assertNotIn(call["cwd"], schema_path.parents)
            else:
                self.assertEqual(
                    schema, json.loads(option(call["args"], "--json-schema"))
                )

    def test_an_unknown_cli_is_rejected(self):
        with self.assertRaises(ValueError):
            model_call.ask("other", "prompt")


class WithTools(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.plugin = Path(directory.name) / "plugin"
        (self.plugin / "skills/a").mkdir(parents=True)
        (self.plugin / "skills/a/SKILL.md").write_text("invented skill")
        (self.plugin / ".env").write_text("invented=1")

    def run_turns(self, cli, host, turns=("first",)):
        errors = io.StringIO()
        with (
            mock.patch.object(model_call, "_run", host),
            contextlib.redirect_stderr(errors),
            model_call.HostRun(cli, self.plugin) as run,
        ):
            results = [run.turn(text) for text in turns]
            seen = {
                "root": run.root,
                "copied": (run.plugin / "skills/a/SKILL.md").is_file(),
                "env_file": (run.plugin / ".env").exists(),
                "skills_in_project": (
                    run.project / ".agents/skills/a/SKILL.md"
                ).is_file(),
            }
        self.assertFalse(seen["root"].exists())
        return results, seen, errors.getvalue()

    def test_claude_runs_in_a_confined_fresh_project_and_continues_the_session(self):
        host = FakeHost()
        with mock.patch.dict(os.environ, {"INVENTED_TOKEN": "x"}):
            results, seen, errors = self.run_turns("claude", host, ("first", "second"))
        self.assertEqual((True, False), (seen["copied"], seen["env_file"]))
        first, second = (call["args"] for call in host.calls)
        self.assertEqual(str(seen["root"] / "plugin"), option(first, "--plugin-dir"))
        self.assertEqual(
            ("project", "Skill,Bash,Read,Write,Edit"),
            (option(first, "--setting-sources"), option(first, "--tools")),
        )
        self.assertIn("--strict-mcp-config", first)
        self.assertEqual(
            ["WebFetch", "WebSearch"],
            first[
                first.index("--disallowedTools") + 1 : first.index("--disallowedTools")
                + 3
            ],
        )
        settings = json.loads(option(first, "--settings"))
        self.assertEqual(
            {
                "enabled": True,
                "failIfUnavailable": True,
                "allowUnsandboxedCommands": False,
                "filesystem": {
                    "denyRead": [
                        "~/",
                        str(seen["root"].parent),
                        "/private/tmp",
                        "/Volumes",
                    ],
                    "allowRead": [str(seen["root"])],
                },
            },
            settings["sandbox"],
        )
        self.assertEqual(
            {
                "blockReadsOutsideWorkingDirectories": True,
                "blockWritesOutsideWorkingDirectories": True,
            },
            settings["permissions"],
        )
        self.assertEqual(option(first, "--session-id"), option(second, "--resume"))
        env = host.calls[0]["env"]
        self.assertEqual(str(seen["root"] / "data"), env["XDG_CONFIG_HOME"])
        self.assertNotIn("INVENTED_TOKEN", env)
        self.assertNotIn("TMPPREFIX", env)
        self.assertEqual(
            ["The host keeps the session history of this run."], results[0]["notices"]
        )
        self.assertIn("NOTICE: The host keeps", errors)

    def test_codex_says_that_reading_is_not_restricted_and_resumes_the_thread(self):
        host = FakeHost(
            json.dumps({"type": "thread.started", "thread_id": "invented-thread"})
        )
        results, seen, errors = self.run_turns("codex", host, ("first", "second"))
        self.assertTrue(seen["skills_in_project"])
        self.assertIn(
            "Reading is not restricted in a Codex run.", results[0]["notices"]
        )
        self.assertIn("Reading is not restricted", errors)
        first, second = (call["args"] for call in host.calls)
        for args in (first, second):
            for flag in (
                "--ignore-user-config",
                'sandbox_mode="workspace-write"',
                'web_search="disabled"',
                "plugins",
            ):
                self.assertIn(flag, args)
            self.assertIn("sandbox_workspace_write.exclude_slash_tmp=true", args)
            self.assertIn(
                "sandbox_workspace_write.writable_roots="
                + json.dumps([str(seen["root"] / "data")]),
                args,
            )
        self.assertEqual(["resume", "invented-thread"], [second[2], second[-2]])
        self.assertEqual(str(seen["root"] / "tmp"), host.calls[0]["env"]["TMPDIR"])

    def test_a_plugin_with_hooks_is_named(self):
        (self.plugin / "hooks").mkdir()
        results, _, _ = self.run_turns("claude", FakeHost())
        self.assertIn(
            "Hooks of the tested plugin run outside the sandbox.", results[0]["notices"]
        )

    def test_a_link_in_the_plugin_folder_is_refused_before_a_host_starts(self):
        (self.plugin / "skills/link").symlink_to(self.plugin / "skills/a")
        host = FakeHost()
        with self.assertRaises(ValueError):
            self.run_turns("claude", host)
        self.assertEqual([], host.calls)

    def test_a_claude_code_too_old_to_confine_the_file_tools_is_refused(self):
        with (
            mock.patch.object(
                model_call,
                "_run",
                lambda *a, **k: {
                    "code": 0,
                    "stdout": "2.1.300 (Claude Code)",
                    "stderr": "",
                },
            ),
            self.assertRaises(RuntimeError),
        ):
            model_call.HostRun("claude", self.plugin).__enter__()


if __name__ == "__main__":
    unittest.main()

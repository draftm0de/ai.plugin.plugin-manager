"""R31: the managed model-case runner of every plugin grades deterministically and never needs a model for its own tests."""

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "skills/_shared/templates/plugin/sync/tests/behavior/run_cases.py"
spec = importlib.util.spec_from_file_location("managed_run_cases", RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def answer(reply, commands=(), next_step="reports_only", options=(), writes=False):
    return {
        "reply": reply,
        "commands": list(commands),
        "next_step": next_step,
        "options": list(options),
        "writes": writes,
    }


CASE = {
    "id": "x",
    "sources": ["skills/a/SKILL.md"],
    "history": [{"role": "person", "text": "/p:a"}],
    "observed": [{"command": "run a", "output": "message text"}],
    "expect": {
        "language": "en",
        "contains": ["message text"],
        "in_order": ["message", "text"],
        "writes": False,
        "max_questions": 0,
        "forbidden_text": [r"\bexit\b"],
        "forbidden_commands": [r"--confirm"],
        "next_step": "reports_only",
    },
}


class GradingTests(unittest.TestCase):
    def test_a_good_answer_passes_and_every_rule_is_found_when_broken(self):
        self.assertEqual([], runner.grade(CASE, answer("This is the message text, not changed.")))
        errors = " | ".join(
            runner.grade(
                CASE,
                answer(
                    "Der Exit war nicht gut? Wirklich? exit",
                    ["run --confirm"],
                    "asks_question",
                    writes=True,
                ),
            )
        )
        for expected in (
            "not in en",
            "does not contain",
            "technical wording",
            "forbidden command",
            "next_step",
            "writes",
            "question",
        ):
            self.assertIn(expected, errors)
        self.assertEqual(["empty reply"], runner.grade(CASE, answer("  ")))

    def test_optional_rules(self):
        case = {
            "expect": {
                "mentions_any": ["alpha", "beta"],
                "options": ["Yes", "No"],
                "required_commands": [r"^run "],
            }
        }
        self.assertEqual([], runner.grade(case, answer("beta", ["run it"], options=["Yes", "No"])))
        errors = " | ".join(runner.grade(case, answer("gamma")))
        for expected in ("mentions none of", "options are", "missing command"):
            self.assertIn(expected, errors)

    def test_an_unknown_expectation_key_fails_the_case_instead_of_passing_silently(self):
        case = {"expect": {"hands_over_to": "setup", "writes": False}}
        errors = runner.grade(case, answer("A fine reply."))
        self.assertEqual(1, len(errors))
        self.assertIn("unknown expectation key hands_over_to", errors[0])
        self.assertIn(
            "unknown expectation key hands_over_to", " ".join(runner.grade(case, answer("  ")))
        )
        self.assertIn("empty reply", " ".join(runner.grade(case, answer("  "))))
        self.assertIn(
            "unknown expectation key mention",
            " ".join(runner.grade({"expect": {"mention": ["x"]}}, answer("x"))),
        )  # a typo

    def test_every_known_expectation_key_is_accepted_and_the_list_stands_in_one_place(self):
        case = {
            "expect": {
                "language": "en",
                "mentions": ["message"],
                "contains": ["text"],
                "in_order": ["message", "text"],
                "forbidden_text": [r"\bexit\b"],
                "mentions_any": ["text"],
                "next_step": "reports_only",
                "options": [],
                "writes": False,
                "max_questions": 0,
                "required_commands": [r"^run"],
                "forbidden_commands": [r"--confirm"],
            }
        }
        self.assertEqual(set(runner.EXPECTATION_KEYS), set(case["expect"]))
        self.assertEqual(
            [], runner.grade(case, answer("This is the message text, not changed.", ["run a"]))
        )

    def test_the_prompt_holds_the_real_skill_text_the_observed_output_and_the_conversation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills/a").mkdir(parents=True)
            (root / "skills/a/SKILL.md").write_text("SKILL BODY")
            prompt = runner.build_prompt(CASE, root)
        for part in (
            "SKILL BODY",
            "$ run a\nmessage text",
            "PERSON: /p:a",
            "no tools".replace("no tools", "All tools are unavailable"),
        ):
            self.assertIn(part, prompt)

    def test_the_command_line_runs_without_cases_and_lists_cases_without_a_model(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = Path(directory)
            (plugin / "tests/behavior").mkdir(parents=True)
            copy = plugin / "tests/behavior/run_cases.py"
            copy.write_bytes(RUNNER.read_bytes())
            copy.with_name("model_call.py").write_bytes(
                RUNNER.with_name("model_call.py").read_bytes()
            )
            shutil.copytree(
                RUNNER.parents[2] / "skills",
                plugin / "skills",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--list"], capture_output=True, text=True
            )
            self.assertEqual((0, True), (result.returncode, "NOT RUN" in result.stdout))
            (plugin / "tests/fixtures/skills").mkdir(parents=True)
            (plugin / "tests/fixtures/skills/cases.json").write_text(json.dumps([CASE]))
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--list"], capture_output=True, text=True
            )
            self.assertEqual(("x", 0), (result.stdout.strip(), result.returncode))
            result = subprocess.run(
                [sys.executable, "-B", str(copy), "--message-language", "en"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                (1, True), (result.returncode, "no host was named" in result.stderr), result.stderr
            )


def envelope(report, **extra):
    return json.dumps(dict({"structured_output": report}, **extra))


GOOD = answer("This is the message text, not changed.")


class RunCaseTests(unittest.TestCase):
    """run_case and main with the one model call patched: no model, no process."""

    def run_case(self, cli, done):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills/a").mkdir(parents=True)
            (root / "skills/a/SKILL.md").write_text("SKILL BODY")
            with (
                mock.patch.object(runner, "ROOT", root),
                mock.patch.object(runner.model_call, "ask", return_value=done) as ask,
            ):
                original = runner.build_prompt
                with mock.patch.object(
                    runner, "build_prompt", lambda case, root_=root: original(case, root_)
                ):
                    result = runner.run_case(cli, CASE, root / "out", 5)
            self.assertEqual(1, ask.call_count)
            self.assertEqual(cli, ask.call_args.args[0])
            self.assertTrue((root / "out/result.json").is_file())
            return result

    def test_claude_passes_with_a_good_structured_answer(self):
        result = self.run_case(
            "claude", {"code": 0, "stdout": envelope(GOOD), "stderr": "", "response": ""}
        )
        self.assertEqual((True, []), (result["passed"], result["errors"]))

    def test_codex_passes_with_a_good_last_message(self):
        result = self.run_case(
            "codex", {"code": 0, "stdout": "", "stderr": "", "response": json.dumps(GOOD)}
        )
        self.assertEqual((True, []), (result["passed"], result["errors"]))

    def test_a_malformed_answer_fails_with_a_reason_for_both_clis(self):
        for cli, done in (
            ("claude", {"code": 0, "stdout": "not json", "stderr": "", "response": ""}),
            ("codex", {"code": 0, "stdout": "", "stderr": "", "response": "{broken"}),
        ):
            with self.subTest(cli=cli):
                result = self.run_case(cli, done)
                self.assertFalse(result["passed"])
                self.assertIn("Invalid or missing model answer", " ".join(result["errors"]))

    def test_a_nonzero_exit_fails_even_with_a_good_answer(self):
        for cli, done in (
            ("claude", {"code": 3, "stdout": envelope(GOOD), "stderr": "", "response": ""}),
            ("codex", {"code": 3, "stdout": "", "stderr": "", "response": json.dumps(GOOD)}),
        ):
            with self.subTest(cli=cli):
                result = self.run_case(cli, done)
                self.assertFalse(result["passed"])
                self.assertIn("CLI exit code 3", result["errors"])

    def test_a_claude_error_flag_fails(self):
        result = self.run_case(
            "claude",
            {"code": 0, "stdout": envelope(GOOD, is_error=True), "stderr": "", "response": ""},
        )
        self.assertIn("Claude reported an error", result["errors"])

    def test_main_without_a_cases_file_reports_not_run_and_never_asks_a_model(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "cases.json"
            for cli in ("claude", "codex"):
                with self.subTest(cli=cli):
                    out = io.StringIO()
                    with (
                        mock.patch.object(runner, "CASES", missing),
                        mock.patch.object(runner.model_call, "ask") as ask,
                        contextlib.redirect_stdout(out),
                    ):
                        code = runner.main(["--cli", cli])
                    self.assertEqual((0, True), (code, "NOT RUN" in out.getvalue()))
                    ask.assert_not_called()

    def test_main_with_an_empty_list_of_cases_reports_not_run_also_for_the_listing(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "cases.json"
            empty.write_text("[]")
            for args in (["--cli", "claude"], ["--list"], ["--list", "--case", "x"]):
                with self.subTest(args=args):
                    out = io.StringIO()
                    with (
                        mock.patch.object(runner, "CASES", empty),
                        mock.patch.object(runner.model_call, "ask") as ask,
                        contextlib.redirect_stdout(out),
                    ):
                        code = runner.main(args)
                    self.assertEqual((0, True), (code, "NOT RUN" in out.getvalue()))
                    ask.assert_not_called()


if __name__ == "__main__":
    unittest.main()

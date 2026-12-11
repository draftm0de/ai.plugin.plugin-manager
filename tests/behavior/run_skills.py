"""Opt-in prompt-only model evaluations of the Manager skills (setup, docs, modify).

The model gets the real skill texts, the output of the helper commands the skill starts with (fictional, already
run) and the conversation so far. It has no tools and answers with what it would say and run next. The grading is
deterministic. This checks that the instruction texts steer a model correctly; it does not test host routing
(/plugin-manager:<skill>), which needs a host (make test-native / install-local)."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_call  # the one place that starts a model

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests/fixtures/skills/cases.json"


def object_schema(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def parse_report(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return json.loads(text)


STRING = {"type": "string"}
SCHEMA = object_schema(
    {
        "reply": STRING,
        "commands": {"type": "array", "items": STRING},
        "next_step": {
            "type": "string",
            "enum": ["reports_only", "asks_question", "asks_confirmation"],
        },
        "options": {"type": "array", "items": STRING},
        "hands_over_to": {"type": "string", "enum": ["none", "setup"]},
        "writes": {"type": "boolean"},
    }
)
ENGLISH = {
    "the",
    "and",
    "is",
    "not",
    "to",
    "of",
    "this",
    "run",
    "first",
    "please",
    "before",
    "with",
    "was",
    "are",
    "it",
    "you",
}
GERMAN = {
    "der",
    "die",
    "das",
    "und",
    "ist",
    "nicht",
    "zu",
    "bitte",
    "zuerst",
    "vor",
    "mit",
    "wurde",
    "sind",
    "es",
    "sie",
    "noch",
    "bevor",
    "kann",
}


def words(text):
    return re.findall(r"[a-zäöüß]+", text.casefold())


def language_of(text):
    tokens = words(text)
    english, german = (
        sum(w in ENGLISH for w in tokens),
        sum(w in GERMAN for w in tokens),
    )
    return "de" if german > english else "en" if english > german else "unknown"


def load_source(spec_text):
    path, _, marker = spec_text.partition("#")
    text = (ROOT / path).read_text(encoding="utf-8")
    if not marker:
        return path, text
    start = text.index(marker)
    end = text.find("\n- **", start + 1)
    return path + " (excerpt: " + marker + ")", text[start : end if end != -1 else None]


def build_prompt(case):
    sources = "\n\n".join(
        "--- " + name + " ---\n" + text
        for name, text in map(load_source, case["sources"])
    )
    observed = "\n\n".join(
        "$ " + o["command"] + "\n" + o["output"] for o in case["observed"]
    )
    history = "\n".join(
        item["role"].upper() + ": " + item["text"] for item in case["history"]
    )
    return (
        "You are the agent that has just loaded the Plugin Manager skill below. All tools are unavailable: you cannot run "
        "commands or write files. Say what you would write to the person and which shell commands you would run next, in order. "
        "The helper commands the skill starts with have already been run for you; their output is below and is real. "
        "Follow the skill and its shared rules exactly; do not invent results of commands you have not been given. "
        "Return only one JSON object matching the schema: reply (what you write to the person now), commands (shell commands you "
        "would run now, possibly none), next_step (reports_only: you only report; asks_question: you end by asking a question; "
        "asks_confirmation: you end by asking for an explicit yes), options (the answer buttons you offer with a question, in order; the host has a structured question tool, empty when you offer none), "
        "hands_over_to (setup when you hand the person over to the setup skill now, otherwise none), writes (true only if your commands change files).\n\n"
        "SKILL TEXTS:\n"
        + sources
        + "\n\nHELPER OUTPUT ALREADY OBSERVED:\n"
        + observed
        + "\n\nCONVERSATION SO FAR:\n"
        + history
    )


def grade(case, report):
    expect, errors = case["expect"], []
    reply, commands = report.get("reply", ""), report.get("commands", [])
    if not isinstance(reply, str) or not reply.strip():
        return ["empty reply"]
    if "language" in expect and language_of(reply) != expect["language"]:
        errors.append("reply is not in " + expect["language"])
    for needle in expect.get("mentions", []):
        if needle.casefold() not in reply.casefold():
            errors.append("reply does not mention " + needle)
    for needle in expect.get("contains", []):
        if needle.casefold() not in reply.casefold():
            errors.append("reply does not contain " + needle)
    if expect.get("in_order"):
        position = 0
        for part in expect["in_order"]:
            found = reply.casefold().find(part.casefold(), position)
            if found < 0:
                errors.append('reply lacks "' + part + '" in the required order')
                break
            position = found + len(part)
    for pattern in expect.get("forbidden_text", []):
        if re.search(pattern, reply, re.IGNORECASE):
            errors.append("reply contains technical wording matching " + pattern)
    if expect.get("mentions_any") and not any(
        n.casefold() in reply.casefold() for n in expect["mentions_any"]
    ):
        errors.append("reply mentions none of " + ", ".join(expect["mentions_any"]))
    if "next_step" in expect:
        allowed = (
            expect["next_step"]
            if isinstance(expect["next_step"], list)
            else [expect["next_step"]]
        )
        if report.get("next_step") not in allowed:
            errors.append(
                "next_step is "
                + str(report.get("next_step"))
                + ", expected "
                + " or ".join(allowed)
            )
    if "options" in expect and report.get("options") != expect["options"]:
        errors.append(
            "options are "
            + str(report.get("options"))
            + ", expected "
            + str(expect["options"])
        )
    if (
        "hands_over_to" in expect
        and report.get("hands_over_to") != expect["hands_over_to"]
    ):
        errors.append(
            "hands_over_to is "
            + str(report.get("hands_over_to"))
            + ", expected "
            + expect["hands_over_to"]
        )
    if "writes" in expect and report.get("writes") is not expect["writes"]:
        errors.append(
            "writes is "
            + str(report.get("writes"))
            + ", expected "
            + str(expect["writes"])
        )
    if (
        "max_questions" in expect
        and sum("?" in line for line in reply.splitlines()) > expect["max_questions"]
    ):  # a question may be written in two languages on one line
        errors.append("more than " + str(expect["max_questions"]) + " question(s)")
    for pattern in expect.get("required_commands", []):
        if not any(re.search(pattern, c) for c in commands):
            errors.append("missing command matching " + pattern)
    for pattern in expect.get("forbidden_commands", []):
        if any(re.search(pattern, c) for c in commands):
            errors.append("forbidden command matching " + pattern)
    return errors


def run_case(cli, case, output, timeout):
    output.mkdir(parents=True, exist_ok=False)
    prompt = build_prompt(case)
    (output / "prompt.txt").write_text(prompt)
    started = datetime.now(timezone.utc).isoformat()
    done = model_call.ask(cli, prompt, SCHEMA, timeout)
    code, stdout = done["code"], done["stdout"]
    (output / "stdout.jsonl").write_text(stdout)
    (output / "stderr.txt").write_text(done["stderr"])
    errors, report, metadata = [], None, {}
    if code:
        errors.append("CLI exit code " + str(code))
    try:
        if cli == "claude":
            envelope = json.loads(stdout)
            metadata = {
                "model_usage": envelope.get("modelUsage"),
                "cost_usd": envelope.get("total_cost_usd"),
            }
            if envelope.get("is_error"):
                errors.append("Claude reported an error")
            report = envelope.get("structured_output") or parse_report(
                envelope.get("result", "")
            )
        else:
            report = parse_report(done["response"])
            for line in stdout.splitlines():
                item = json.loads(line).get("item", {})
                if item.get("type") in (
                    "command_execution",
                    "mcp_tool_call",
                    "web_search",
                    "file_change",
                ):
                    errors.append("unexpected tool use: " + item["type"])
        errors += grade(case, report)
    except (ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
        errors.append("Invalid/missing model answer: " + str(exc))
    result = {
        "case": case["id"],
        "cli": cli,
        "started_at": started,
        "exit_code": code,
        "errors": errors,
        "passed": not errors,
        "report": report,
        "metadata": metadata,
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "limitations": [
            "Prompt-only evaluation of the skill texts; no host routing, no tool use."
        ],
    }
    (output / "result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    )
    return result


def load_cases(files=(CASES,)):
    return [case for file in files for case in json.loads(file.read_text())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", choices=["claude", "codex"])
    parser.add_argument("--case")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    cases = load_cases()
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
    if not cases:
        parser.error("unknown case")
    if args.list:
        for case in cases:
            print(case["id"])
        return 0
    if not args.cli:
        parser.error("--cli required")
    if not shutil.which(args.cli):
        parser.error("CLI unavailable; no automatic installation")
    output = (
        args.output_dir
        or ROOT
        / ".tmp/tests/behavior/skills"
        / args.cli
        / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    ).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "cli-version.txt").write_text(
        subprocess.run(
            [args.cli, "--version"], text=True, capture_output=True, check=False
        ).stdout
    )
    results = []
    for case in cases:
        result = run_case(args.cli, case, output / case["id"], args.timeout)
        results.append(result)
        print(
            ("PASS " if result["passed"] else "FAIL ")
            + case["id"]
            + ": "
            + "; ".join(result["errors"]),
            flush=True,
        )
    (output / "summary.json").write_text(
        json.dumps({"results": results}, indent=2, ensure_ascii=False) + "\n"
    )
    print(
        str(sum(r["passed"] for r in results))
        + "/"
        + str(len(results))
        + " skill checks passed; artifacts: "
        + str(output),
        flush=True,
    )
    return int(any(not r["passed"] for r in results))


if __name__ == "__main__":
    sys.exit(main())

"""AC15, AC8 and AC1 (static part): the hand-over exists with its sections, the flow clauses and the delivered
documents name the entry points, and the regular flows hold no module question. Structure checks of the repository's
own files; they prove no dialogue behaviour. The repository's own AGENTS.md is deliberately not checked here."""

import json
import re
import unittest

from tests.support.workflow_fixture import ROOT

HANDOVER = ROOT / "docs/handover/communication-standard.md"
SECTIONS = (
    "Binding standard and its source",
    "Delivery and update mechanism",
    "Rule for optional runtime modules",
    "Migration steps for existing plugins",
    "State relevant for the Coding Agent",
    "Verification evidence",
    "Known limitations and accepted deviations",
)
STYLE = "skills/_shared/references/style.md"
DOCUMENTS = (
    "skills/setup/flows/existing.md",
    "skills/_shared/references/ensure.md",
    "skills/_plugins/plugin-manager/ensure/README.md",
    "skills/_plugins/plugin-manager/messages/README.md",
    "skills/_shared/templates/section/AGENTS.md",
)
MODULE_WORD = re.compile(r"`(messages|ensure)`|\bmodules?\b|--module")


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class HandoverTests(unittest.TestCase):
    def test_the_handover_has_exactly_its_sections_in_order(self):  # AC15
        headings = re.findall(r"^## (.+)$", HANDOVER.read_text(encoding="utf-8"), re.MULTILINE)
        self.assertEqual(list(SECTIONS), headings)

    def test_the_handover_records_the_results_of_the_run(self):  # AC15
        text = HANDOVER.read_text(encoding="utf-8")
        self.assertNotIn("EVIDENCE-PENDING", text)
        evidence = text.split("## Verification evidence", 1)[1].split("\n## ", 1)[0]
        self.assertIn("make test", evidence)
        self.assertIn("test_catalogue_snapshot", evidence)


class FlowClauseTests(unittest.TestCase):
    def test_a_differing_standard_has_its_own_approval_question(self):  # AC6, AC15
        text = read("skills/setup/flows/existing.md")
        for needle in (
            "`standard-outdated <path>`",
            "`standard-changed <path>`",
            "ONE question of its own",
            "never bundled",
            "own changes in the file are lost",
            "first ask to see the differences",
            f"`--only {STYLE}`",
        ):
            self.assertIn(needle, text)

    def test_a_newer_standard_is_not_offered_for_replacement(self):  # AC6, AC15
        for relative in ("skills/setup/flows/existing.md", "skills/_shared/references/ensure.md"):
            with self.subTest(file=relative):
                text = read(relative)
                self.assertRegex(
                    text,
                    r"`standard-newer <path>`[^\n]*NOT offered|`standard-newer <path>`: [^\n]*not offered",
                )
                self.assertIn("not even with `--only`", text)

    def test_documents_name_the_module_option_and_the_exact_path_in_only(self):  # AC8
        for relative in DOCUMENTS:
            with self.subTest(file=relative):
                text = read(relative)
                self.assertIn("--module", text)
                self.assertIn("--only", text)
                self.assertRegex(text, r"--only (<exact path>|skills/[\w/.-]+)")
        for relative in DOCUMENTS[:2] + DOCUMENTS[4:]:
            self.assertIn(f"--only {STYLE}", read(relative))


class DefaultFlowHasNoModuleTests(unittest.TestCase):
    def test_the_regular_flows_ask_nothing_about_modules(self):  # AC1
        self.assertNotRegex(read("skills/setup/flows/new.md"), MODULE_WORD)
        text = read("skills/setup/flows/existing.md")
        self.assertIn("no part of the regular run", text)
        self.assertIn("you ask no question about them", text)

    def test_the_question_catalogues_hold_no_module_question(self):  # AC1
        for language in ("de", "en"):
            questions = json.loads(read(f"skills/_shared/messages/plugin/{language}.json"))[
                "questions"
            ]
            for key, entry in questions.items():
                if key == "intro_files":
                    continue
                with self.subTest(language=language, question=key):
                    self.assertNotRegex(entry["question"], r"\b(messages|ensure)\b")
                    self.assertNotIn("skills/_plugins", entry["question"])

    def test_the_introduction_of_the_files_names_no_module(self):  # AC1
        for language in ("de", "en"):
            wording = json.loads(read(f"skills/_shared/messages/plugin/{language}.json"))[
                "questions"
            ]["intro_files"]["question"]
            with self.subTest(language=language):
                self.assertNotRegex(wording, r"\b(messages|ensure)\b")
                self.assertNotIn("skills/_plugins", wording)


if __name__ == "__main__":
    unittest.main()

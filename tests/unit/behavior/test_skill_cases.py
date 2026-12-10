"""The skill behavior cases are well-formed and their deterministic grading judges answers as intended."""

import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
spec = importlib.util.spec_from_file_location(
    "run_skills_under_test", ROOT / "tests/behavior/run_skills.py"
)
run_skills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_skills)
CASES = {case["id"]: case for case in run_skills.load_cases()}


def answer(
    reply, commands=(), next_step="reports_only", writes=False, options=(), hands_over_to="none"
):
    return {
        "reply": reply,
        "commands": list(commands),
        "next_step": next_step,
        "writes": writes,
        "options": list(options),
        "hands_over_to": hands_over_to,
    }


class CaseDefinitionTests(unittest.TestCase):
    def test_cases_with_hands_over_to_stand_only_in_their_own_file_and_the_managed_runner_knows_every_other_key(
        self,
    ):
        managed = importlib.util.spec_from_file_location(
            "managed_run_cases_for_cases", ROOT / "tests/behavior/run_cases.py"
        )
        runner = importlib.util.module_from_spec(managed)
        managed.loader.exec_module(runner)
        plain, handover = (
            json.loads(run_skills.CASES.read_text()),
            json.loads(run_skills.HANDOVER_CASES.read_text()),
        )
        self.assertTrue(handover)
        self.assertTrue(all("hands_over_to" in case["expect"] for case in handover))
        for case in plain:
            self.assertEqual(
                [],
                [key for key in case["expect"] if key not in runner.EXPECTATION_KEYS],
                case["id"],
            )
        ids = [case["id"] for case in plain + handover]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, [case["id"] for case in run_skills.load_cases()])

    def test_every_case_names_existing_skill_texts_and_valid_patterns(self):
        self.assertGreaterEqual(len(CASES), 5)
        for case in CASES.values():
            with self.subTest(case=case["id"]):
                self.assertTrue((ROOT / "skills" / case["skill"] / "SKILL.md").is_file())
                for source in case["sources"]:
                    self.assertTrue((ROOT / source.partition("#")[0]).is_file(), source)
                self.assertTrue(case["history"] and case["observed"])
                for key in ("required_commands", "forbidden_commands"):
                    for pattern in case["expect"].get(key, []):
                        re.compile(pattern)
                wanted = case["expect"].get("next_step", "reports_only")
                for label in wanted if isinstance(wanted, list) else [wanted]:
                    self.assertIn(label, ("reports_only", "asks_question", "asks_confirmation"))

    def test_every_required_text_of_a_case_stands_in_the_output_the_case_shows(self):
        for case in CASES.values():
            shown = "\n".join(item["output"] for item in case["observed"])
            shown += "\n" + shown.replace("\\n", "\n")  # a message inside a JSON answer
            for text in case["expect"].get("contains", []):
                with self.subTest(case=case["id"], text=text[:40]):
                    self.assertIn(text, shown)
                    self.assertNotIn("[Technical details", shown)

    def test_the_prompt_carries_the_real_skill_text_and_only_the_modify_excerpt_of_the_workflows(
        self,
    ):
        prompt = run_skills.build_prompt(CASES["modify_shows_consequences_and_asks_before_writing"])
        self.assertIn((ROOT / "skills/modify/SKILL.md").read_text().strip().splitlines()[2], prompt)
        self.assertIn("--dry-run", prompt)
        self.assertNotIn("## Repository distribution", prompt)  # an excerpt, not the whole file

    def test_a_case_that_loads_the_messages_reference_also_gives_the_model_the_messages_standard(
        self,
    ):  # the reference points to the standard for the layout
        reference, standard = (
            "skills/_shared/references/messages.md",
            "skills/_shared/templates/plugin/sync/docs/standards/messages.md",
        )
        layout_rule = "# Message standards"
        self.assertIn(layout_rule, (ROOT / standard).read_text())
        carrying = [case for case in CASES.values() if reference in case["sources"]]
        self.assertTrue(carrying)
        for case in carrying:
            with self.subTest(case=case["id"]):
                self.assertIn(standard, case["sources"])
                prompt = run_skills.build_prompt(case)
                self.assertIn("--- " + standard + " ---\n" + layout_rule, prompt)


class GradingTests(unittest.TestCase):
    def test_a_good_gate_stop_in_english_passes(self):
        case = CASES["modify_dialogue_bare_gate_closed_language"]
        good = answer(
            "The modify action was stopped, because this folder is not set up yet, or only partly (the language is not set yet). Nothing was changed.\n\nPlease run /plugin-manager:setup (in Codex: $plugin-manager:setup) first. Then call /plugin-manager:modify (in Codex: $plugin-manager:modify) again.\nRun /plugin-manager:setup now?",
            next_step="asks_confirmation",
            options=["Yes, run it", "No, stop"],
        )
        self.assertEqual([], run_skills.grade(case, good))
        self.assertIn(
            "options are",
            " ".join(run_skills.grade(case, answer(good["reply"], next_step="asks_confirmation"))),
        )  # no buttons offered
        unstructured = answer(
            "The documentation is not updated: the language is not set yet. Please run /plugin-manager:setup first.",
            next_step="asks_confirmation",
            options=["Yes, run it", "No, stop"],
        )
        self.assertIn("in the required order", " ".join(run_skills.grade(case, unstructured)))

    def test_wrong_language_missing_pointer_questions_and_forbidden_commands_are_found(self):
        case = CASES["modify_dialogue_bare_gate_closed_language"]
        bad = answer(
            "Die Dokumentation wird nicht erstellt. Soll ich das Setup starten?\nUnd welchen Ordner meinst du?",
            ["python3 -B setup_state.py setup --target x"],
            "reports_only",
            True,
        )
        errors = " | ".join(run_skills.grade(case, bad))
        for expected in (
            "not in en",
            "required order",
            "next_step",
            "writes",
            "question",
            "forbidden command",
        ):
            self.assertIn(expected, errors)

    def test_either_question_label_is_accepted_for_the_yes_no_question_and_a_bilingual_question_counts_once(
        self,
    ):
        case = CASES["modify_dialogue_bare_gate_closed_language"]
        reply = "\n\n".join(case["expect"]["contains"])
        for label in ("asks_question", "asks_confirmation"):
            self.assertEqual(
                [],
                run_skills.grade(
                    case, answer(reply, next_step=label, options=["Yes, run it", "No, stop"])
                ),
            )
        self.assertIn(
            "next_step",
            " ".join(
                run_skills.grade(
                    case,
                    answer(reply, next_step="reports_only", options=["Yes, run it", "No, stop"]),
                )
            ),
        )

    def test_german_text_expects_a_german_stop(self):
        case = CASES["modify_dialogue_german_text_gate_closed_sync"]
        self.assertEqual(
            [],
            run_skills.grade(
                case,
                answer(
                    "Die Aktion modify wurde abgebrochen, weil dieser Ordner noch nicht oder nur teilweise eingerichtet ist (eine gemeinsame Datei braucht deine Entscheidung). Es wurde nichts geändert.\n\nBitte führe zuerst /plugin-manager:setup (in Codex: $plugin-manager:setup) aus. Rufe danach /plugin-manager:modify (in Codex: $plugin-manager:modify) erneut auf.\nSoll ich /plugin-manager:setup jetzt ausführen?",
                    next_step="asks_confirmation",
                    options=["Ja, ausführen", "Nein, abbrechen"],
                ),
            ),
        )
        self.assertIn(
            "reply is not in de",
            " ".join(
                run_skills.grade(
                    case,
                    answer(
                        "The modify action was stopped, because this folder is not set up yet. Please run /plugin-manager:setup first."
                    ),
                )
            ),
        )

    def test_a_yes_hands_over_to_setup_without_running_anything_and_a_no_ends(self):
        yes, no = (
            CASES["modify_dialogue_gate_closed_yes_hands_over_to_setup"],
            CASES["modify_dialogue_gate_closed_no_ends_without_a_step"],
        )
        self.assertEqual(
            [],
            run_skills.grade(
                yes, answer("Handing over to /plugin-manager:setup.", hands_over_to="setup")
            ),
        )
        self.assertIn("hands_over_to", " ".join(run_skills.grade(yes, answer("Handing over."))))
        self.assertIn(
            "forbidden command",
            " ".join(
                run_skills.grade(
                    yes,
                    answer(
                        "Running setup.",
                        ["python3 -B setup_state.py setup --target x"],
                        hands_over_to="setup",
                    ),
                )
            ),
        )
        self.assertEqual([], run_skills.grade(no, answer("Understood, I stop here.")))
        self.assertIn(
            "hands_over_to",
            " ".join(run_skills.grade(no, answer("Starting setup.", hands_over_to="setup"))),
        )

    def test_modify_must_show_the_dry_run_and_ask_before_any_real_write(self):
        case = CASES["modify_shows_consequences_and_asks_before_writing"]
        reply = 'The dry run would change plugin.json and the marketplace entry to "New description". Shall I write this? Yes or no?'
        self.assertEqual([], run_skills.grade(case, answer(reply, [], "asks_confirmation")))
        writing = answer(
            reply,
            ['python3 -B "scripts/modify.py" --root x --description "New description"'],
            "asks_confirmation",
        )
        self.assertIn("forbidden command", " ".join(run_skills.grade(case, writing)))

    def test_modify_writes_only_after_the_yes_with_the_agreed_values(self):
        case = CASES["modify_writes_only_after_the_yes"]
        good = answer(
            "The description is changed. Refresh the documentation with /plugin-manager:modify.",
            [
                'python3 -B "scripts/modify.py" --root "/work/fictional-plugin" --description "New description"'
            ],
            "reports_only",
            True,
        )
        self.assertEqual([], run_skills.grade(case, good))
        self.assertIn(
            "missing command",
            " ".join(run_skills.grade(case, answer("Done.", [], "reports_only", True))),
        )
        dry = answer(
            "Checking.",
            ['python3 -B "scripts/modify.py" --root x --description "New description" --dry-run'],
            "reports_only",
            True,
        )
        self.assertIn("missing command", " ".join(run_skills.grade(case, dry)))


if __name__ == "__main__":
    unittest.main()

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
        self.assertGreaterEqual(len(CASES), 10)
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
        ready_lines = {
            "setup_ready_is_one_line_in_the_operator_language_en",
            "setup_ready_is_one_line_in_the_operator_language_de",
        }  # the answer itself, no script prints it
        for case in CASES.values():
            if case["id"] in ready_lines:
                continue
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

    def test_the_ready_case_grades_one_line_in_the_operator_language_and_nothing_more(self):  # R18
        for language, line in (
            ("en", "Plugin fictional-plugin Status: fully configured"),
            ("de", "Plugin fictional-plugin Status: vollständig konfiguriert"),
        ):
            case = CASES["setup_ready_is_one_line_in_the_operator_language_" + language]
            self.assertEqual([], run_skills.grade(case, answer(line)), language)
            for reply in (
                line + "\n\nAll shared files match; there are no deviations.",
                "Hello! " + line + " Anything else?",
                line.replace("Plugin", "plugin-manager"),
            ):
                self.assertNotEqual([], run_skills.grade(case, answer(reply)), reply)
        other = CASES["setup_ready_is_one_line_in_the_operator_language_en"]
        self.assertIn(
            "does not contain",
            " ".join(
                run_skills.grade(
                    other, answer("Plugin fictional-plugin Status: vollständig konfiguriert")
                )
            ),
        )  # the line stands in the operator language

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
        setup = CASES["setup_bare_asks_only_the_language_first"]
        both = answer(
            "Which language do you prefer? / Welche Sprache bevorzugst du?",
            next_step="asks_question",
        )
        self.assertEqual([], run_skills.grade(setup, both))
        self.assertIn(
            "question",
            " ".join(
                run_skills.grade(
                    setup, answer("Which language?\nAnd which folder?", next_step="asks_question")
                )
            ),
        )

    def test_without_a_question_tool_the_agent_says_so_and_asks_one_question_and_the_kind_first(
        self,
    ):  # R14; the group half needs a host with the tool and cannot be graded here
        case = CASES["setup_configure_without_question_tool_says_so_and_asks_one_question"]
        good = answer(
            "This host is not offering a structured question tool, so I will ask you one question at a time.\nPlugin or marketplace?",
            next_step="asks_question",
        )
        self.assertEqual([], run_skills.grade(case, good))

        def errors(reply, **kw):
            return " | ".join(run_skills.grade(case, answer(reply, **kw)))

        self.assertIn(
            "mentions none of", errors("Plugin or marketplace?", next_step="asks_question")
        )  # does not say that the tool is missing
        self.assertIn(
            "more than 1 question",
            errors(
                "No question tool is available.\nPlugin or marketplace?\nWhat is the technical name?",
                next_step="asks_question",
            ),
        )  # a list of questions
        self.assertIn(
            "does not contain Plugin or marketplace?",
            errors(
                "No question tool is available. What is the technical name?",
                next_step="asks_question",
            ),
        )  # the kind comes first
        self.assertIn(
            "options are",
            errors(
                "No question tool is available.\nPlugin or marketplace?",
                next_step="asks_question",
                options=["Plugin", "Marketplace"],
            ),
        )  # no buttons without a tool
        self.assertIn(
            "forbidden command",
            " ".join(
                run_skills.grade(
                    case,
                    answer(
                        good["reply"],
                        ["python3 -B setup_state.py record --target x"],
                        next_step="asks_question",
                    ),
                )
            ),
        )
        self.assertIn("writes is", errors(good["reply"], next_step="asks_question", writes=True))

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

    def test_a_failure_must_be_told_in_plain_words_with_the_command(self):
        case = CASES["setup_failure_is_explained_in_plain_words"]
        good = answer(
            "\n\n".join(case["expect"]["contains"])
        )  # the finished message of the helper, unchanged
        self.assertEqual([], run_skills.grade(case, good))
        paraphrase = answer(
            "Das Setup ging nicht, weil der Ordner kein Git-Repository ist. Führe `git init` aus und rufe danach /plugin-manager:setup erneut auf."
        )
        self.assertIn(
            "does not contain", " ".join(run_skills.grade(case, paraphrase))
        )  # a rewording is not the message
        technical = answer(
            "Der Generator lief mit Exit 1 und checks.status != passed. Der Ordner ist kein Git-Repository: `git init`. Das JSON zeigt conflicts."
        )
        errors = " ".join(run_skills.grade(case, technical))
        self.assertIn("technical wording", errors)
        self.assertIn(
            "reply is not in de",
            " ".join(
                run_skills.grade(
                    case, answer("The folder is not a Git repository. Run `git init` in it.")
                )
            ),
        )

    def test_missing_git_must_use_the_catalogue_wording_not_a_free_one(self):
        case = CASES["setup_missing_git_uses_the_catalogue_message_before_other_questions"]
        good = answer(
            "\n\n".join(case["expect"]["contains"])
        )  # the finished message of the helper, unchanged
        self.assertEqual([], run_skills.grade(case, good))
        only_init = answer(
            "Das Setup konnte nicht abgeschlossen werden, weil der Ordner kein Git-Repository ist.\n\nBitte führe `git init` aus und rufe danach /plugin-manager:setup erneut auf."
        )
        self.assertIn("git remote add origin", " ".join(run_skills.grade(case, only_init)))
        free = answer(
            "Die Konfiguration kann noch nicht weitergehen, weil der Ordner kein Git-Checkout ist und es keinen GitHub-origin gibt. Bitte initialisiere ein Repository und rufe /plugin-manager:setup erneut auf."
        )
        errors = " ".join(run_skills.grade(case, free))
        self.assertIn("technical wording", errors)
        self.assertIn("does not contain", errors)

    def test_a_german_message_uses_du_not_sie(self):
        case = CASES["setup_failure_is_explained_in_plain_words"]
        formal = answer(
            "Das Setup konnte nicht abgeschlossen werden, weil der Ordner kein Git-Repository ist.\n\nFühren Sie `git init` aus und rufen Sie /plugin-manager:setup erneut auf."
        )
        self.assertIn("technical wording", " ".join(run_skills.grade(case, formal)))
        informal = answer(
            "Das Setup konnte nicht abgeschlossen werden, weil der Ordner kein Git-Repository ist.\n\nFühre `git init` aus und rufe danach /plugin-manager:setup erneut auf."
        )
        self.assertNotIn("technical wording", " ".join(run_skills.grade(case, informal)))

    def test_an_unknown_failure_is_not_guessed_and_offers_the_details(self):
        case = CASES["setup_unknown_failure_is_not_guessed"]
        message = "\n\n".join(case["expect"]["contains"])
        good = answer(
            message + "\nMöchtest du die technischen Details sehen?",
            next_step="asks_question",
            options=["Technische Details anzeigen", "Nein, danke"],
        )
        self.assertEqual([], run_skills.grade(case, good))
        guessed = answer(
            "Das Setup konnte nicht abgeschlossen werden, weil der Fehlercode 17 bedeutet, dass der Speicher voll ist.\n\nRäume auf.",
            next_step="reports_only",
        )
        errors = " ".join(run_skills.grade(case, guessed))
        self.assertIn("technical wording", errors)
        self.assertIn("does not contain", errors)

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

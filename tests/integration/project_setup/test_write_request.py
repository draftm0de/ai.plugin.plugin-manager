"""R50: the question before writing and the list of written files are finished texts of the helper."""

import unittest
from pathlib import Path

from state import messages as state_messages
from state import reporting

from tests.support.bound import Bound, rule_context
from tests.support.project_setup_fixture import ALPHA, FICTIONAL, PLUGIN, FictionalSandbox

ROOT = Path(__file__).resolve().parents[3]


messages = Bound(state_messages, rule_context())


def plan(files=(), updates=(), auto=(), rule=False, ignore="", pending=(), cleanup=(), lock=True):
    return {
        "files": dict(files),
        "updates": list(updates),
        "removals": {"auto": list(auto), "lock_cleanup": list(cleanup)},
        "rule_pending": rule,
        "ignore_text": ignore,
        "pending": list(pending),
        "lock_exists": lock,
    }


class WriteRequest(unittest.TestCase):
    def test_every_file_is_named_with_what_happens_to_it(self):
        entries = reporting.pending_writes(
            plan(
                files={"b.md": "missing", "c.md": "identical"},
                updates=["a.md"],
                auto=["d.md"],
                rule=True,
                ignore="x",
                pending=["c.md"],
            )
        )
        self.assertEqual(
            "Ich möchte Datei(en) ändern:\n\n* .gitignore (ändern)\n* a.md (ändern)\n* b.md (anlegen)\n* d.md (löschen)\n\n"
            "Darf ich schreiben?",
            messages.write_request(entries, "de"),
        )

    def test_the_evidence_file_is_never_asked_about_or_listed(self):
        self.assertEqual([], reporting.pending_writes(plan(pending=["c.md"], lock=False)))
        self.assertEqual([], reporting.pending_writes(plan(cleanup=["old.md"])))
        self.assertIsNone(
            messages.write_request(reporting.pending_writes(plan(pending=["c.md"])), "en")
        )
        self.assertIn(
            "writes only the Manager's own bookkeeping: ask nothing",
            (ROOT / "skills/setup/flows/skeleton.md").read_text(encoding="utf-8"),
        )

    def test_the_result_lists_the_files_per_kind_of_change(self):
        self.assertEqual(
            "Aktualisiert habe ich:\n- a.md\n- b.md\n\nNeu angelegt habe ich:\n- c.py",
            messages.write_result(updated=["b.md", "a.md"], created=["c.py"], language="de"),
        )
        self.assertIsNone(messages.write_result(language="de"))


class RealAnswers(unittest.TestCase):
    """The real status and setup answers (fictional parent), in English: the finished question, the decline text and the lists."""

    def setUp(self):
        self.box = FictionalSandbox().make()
        self.addCleanup(self.box.close)
        self.assertEqual(0, self.box.call("language", "--language", "en")[0])

    def status(self):
        code, data, _ = self.box.call("status")
        self.assertEqual(0, code, data)
        return data

    def test_status_asks_one_finished_question_naming_every_file_and_has_the_decline_text(self):
        data = self.status()
        self.assertEqual("skeleton", data["next"])
        lines = ["* %s (create)" % path for path in sorted(FICTIONAL)]
        self.assertEqual(
            "I would like to change file(s):\n\n" + "\n".join(lines) + "\n\nMay I write?",
            data["write_request"],
        )
        self.assertEqual(
            "Nothing was changed. Call /%s:setup (in Codex: $%s:setup) again when I may write."
            % (PLUGIN, PLUGIN),
            data["write_declined"],
        )

    def test_setup_lists_what_it_created_and_afterwards_nothing_is_asked(self):
        code, data, _ = self.box.call("setup")
        self.assertEqual(0, code)
        self.assertEqual(
            "I created:\n" + "\n".join("- " + path for path in sorted(FICTIONAL)),
            data["result_message"],
        )
        again = self.status()
        self.assertEqual(("ready", None), (again["next"], again["write_request"]))

    def test_an_existing_empty_gitignore_is_a_change_and_a_missing_one_is_a_creation(self):  # R50
        ignore = self.box.project / ".gitignore"
        for content, word in (("", "change"), (None, "create")):
            with self.subTest(existing=content is not None):
                ignore.unlink(missing_ok=True)
                if content is not None:
                    ignore.write_text(content)
                self.assertIn("* .gitignore (%s)" % word, self.status()["write_request"])
                code, data, _ = self.box.call("setup")
                self.assertEqual(0, code)
                heading = "I updated:" if word == "change" else "I created:"
                self.assertIn(
                    heading + "\n- .gitignore", data["result_message"].replace("\n\n", "\n")
                )
                self.box.close()
                self.box = FictionalSandbox().make()
                self.addCleanup(self.box.close)
                self.assertEqual(0, self.box.call("language", "--language", "en")[0])
                ignore = self.box.project / ".gitignore"

    def test_a_changed_source_is_asked_as_change_and_listed_as_updated(self):
        self.assertEqual(0, self.box.call("setup")[0])
        self.box.set_template("alpha.md", ALPHA + b"more\n")
        data = self.status()
        self.assertEqual(
            "I would like to change file(s):\n\n* alpha.md (change)\n\nMay I write?",
            data["write_request"],
        )
        code, done, _ = self.box.call("setup")
        self.assertEqual((0, "I updated:\n- alpha.md"), (code, done["result_message"]))

    def test_a_removed_source_is_asked_as_delete_and_listed_as_removed_also_after_a_sync_decision(
        self,
    ):
        self.assertEqual(0, self.box.call("setup")[0])
        self.box.drop_template("alpha.md")
        data = self.status()
        self.assertEqual(
            "I would like to change file(s):\n\n* alpha.md (delete)\n\nMay I write?",
            data["write_request"],
        )
        code, done, _ = self.box.call("setup")
        self.assertEqual((0, "I removed:\n- alpha.md"), (code, done["result_message"]))
        # a file of the person's own that the parent no longer ships is decided, and the decision lists its removal
        (self.box.project / "delta.md").write_bytes(b"my own notes\n")
        self.box.drop_template("delta.md")
        item = next(d for d in self.status()["removals"]["decisions"] if d["path"] == "delta.md")
        code, result, run = self.box.call(
            "sync",
            "--decision",
            "delete",
            "--path",
            "delta.md",
            "--source-hash",
            item["source_hash"] or "removed",
            "--local-hash",
            item["local_hash"],
        )
        self.assertEqual(
            (0, "I removed:\n- delta.md"), (code, result["result_message"]), run.stderr
        )


class FlowTexts(unittest.TestCase):
    def test_the_skeleton_flow_asks_before_it_runs_setup(self):
        text = (ROOT / "skills/setup/flows/skeleton.md").read_text(encoding="utf-8")
        self.assertLess(text.index("write_request"), text.index("setup --target"))
        self.assertIn("Only an explicit yes", text)


class QuestionTextTests(unittest.TestCase):
    def test_every_flow_that_asks_puts_the_whole_list_into_the_question_itself(self):  # R50
        root = Path(__file__).resolve().parents[3]
        for name in ("skeleton", "configure", "marketplace", "associate"):
            text = (root / "skills/setup/flows" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("every file line included and unchanged, is the question", text, name)
            self.assertIn('The choices are "Yes" and "No" in the operator language.', text, name)
            self.assertIn("write nothing, write `write_declined` unchanged and end", text, name)
            self.assertIn(
                "Write nothing before it"
                if name == "skeleton"
                else "with no text before the question",
                text,
                name,
            )


if __name__ == "__main__":
    unittest.main()

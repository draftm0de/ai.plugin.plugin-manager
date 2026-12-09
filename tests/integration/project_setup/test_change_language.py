"""R9: the explicit change of the saved operator language of one project (the setup helper `change-language`)."""

import json
import unittest

from tests.integration.project_setup.test_fresh import FreshBase
from tests.support.project_setup_fixture import tree

SAVED = ".project/operator.json"


class ChangeLanguageTests(FreshBase):
    def saved(self, path=None):
        return json.loads(((path or self.p) / SAVED).read_text())

    def test_an_explicit_change_replaces_only_the_preference_of_this_project(self):
        other = self.box.base / "other"
        other.mkdir()
        self.flow("language", "--language", "en")
        self.call("language", "--language", "en", target=other)
        before_other = tree(other)
        before = tree(self.p)
        code, data, _ = self.call("change-language", "--language", "pt-BR")
        self.assertEqual(
            (0, True, True, "en", "pt-BR"),
            (
                code,
                data["ok"],
                data["changed"],
                data["language"]["previous"],
                data["language"]["operator_language"],
            ),
        )
        self.assertEqual({"version": 1, "language": "pt-BR"}, self.saved())
        self.assertEqual({"version": 1, "language": "en"}, self.saved(other))
        self.assertEqual(
            "The operator language of this project is now pt-BR (before: en). Content and documentation languages are unchanged.",
            data["result_message"],
        )
        changed = {path for path in tree(self.p) if tree(self.p)[path] != before.get(path)}
        self.assertEqual({SAVED}, changed)
        self.assertEqual(before_other, tree(other))
        self.assertFalse(any(self.p.rglob(".operator-*")))

    def test_the_result_is_worded_in_the_new_language_and_a_repeat_writes_nothing(self):
        self.flow("language", "--language", "en")
        _, data, _ = self.call("change-language", "--language", "de")
        self.assertEqual(
            "Die Bediensprache dieses Projekts ist jetzt de (vorher: en). Inhalts- und Dokumentationssprachen bleiben unverändert.",
            data["result_message"],
        )
        before = tree(self.p)
        _, again, _ = self.call("change-language", "--language", "de")
        self.assertEqual(
            (False, "Die Bediensprache dieses Projekts ist schon de. Es wurde nichts geändert."),
            (again["changed"], again["result_message"]),
        )
        self.assertEqual(before, tree(self.p))

    def test_a_call_that_only_names_another_language_still_does_not_change_it(self):
        self.flow("language", "--language", "en")
        before = tree(self.p)
        code, out, err = self.box.fails("language", "--language", "de")
        self.assertEqual((1, ""), (code, out))
        self.assertIn("Please either call the action without naming another language", err)
        self.assertIn("or ask explicitly to change the operator language of this project", err)
        self.assertEqual(before, tree(self.p))

    def test_it_stops_without_a_write_when_nothing_is_saved_or_the_state_is_unusable(self):
        before = tree(self.p)
        code, out, err = self.box.fails("change-language", "--language", "en")
        self.assertEqual((1, ""), (code, out))
        self.assertIn("because no operator language is saved yet in", err)
        self.assertEqual(before, tree(self.p))
        self.flow("language", "--language", "en")
        before = tree(self.p)
        code, out, err = self.box.fails("change-language", "--language", "Deutsch!")
        self.assertEqual((1, ""), (code, out))
        self.assertTrue(err.startswith("The setup action could not be completed, because "), err)
        self.assertEqual(before, tree(self.p))
        (self.p / SAVED).write_text("{broken")
        before = tree(self.p)
        code, out, err = self.box.fails("change-language", "--language", "en")
        self.assertEqual((1, ""), (code, out))
        self.assertEqual(before, tree(self.p))


if __name__ == "__main__":
    unittest.main()

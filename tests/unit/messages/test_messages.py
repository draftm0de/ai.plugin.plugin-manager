"""R26: the wording of a failure, its language and the call forms in it."""

import json
import tempfile
import unittest
from pathlib import Path

import repo
import runtime_context

from tests.support.bound import PLUGIN, rule_context, said


class MessagesTests(unittest.TestCase):
    def setUp(self):
        self.context = rule_context()

    def test_a_known_code_is_worded_and_everything_else_says_that_the_cause_is_not_known(
        self,
    ):
        known = said(
            runtime_context.Failure("no_origin", path="/x"), "en", ctx=self.context
        )
        self.assertIn("has no GitHub address yet", known)
        for error in (
            RuntimeError("internal failure code 17"),
            ValueError("free text"),
            KeyError("k"),
        ):
            text = said(error, "de", ctx=self.context)
            self.assertIn("weil die Ursache nicht bekannt ist", text)
            self.assertIn("Ob etwas geändert wurde, ist nicht bekannt.", text)
            self.assertNotIn("17", text)

    def test_the_plugin_name_comes_from_the_context(self):
        text = repo.write_declined("en", context=self.context)
        self.assertIn(f"/{PLUGIN}:setup", text)
        self.assertNotIn("plugin-manager", text)

    def test_the_language_is_the_requested_one_else_the_saved_one_else_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual("en", repo.language_for(tmp))
            self.assertEqual("de", repo.language_for(tmp, "de"))
            saved = Path(tmp) / ".plugins" / "operator.json"
            saved.parent.mkdir()
            saved.write_text(json.dumps({"language": "de"}))
            self.assertEqual("de", repo.language_for(tmp))
            self.assertEqual("en", repo.language_for(tmp, "en"))
            # a passed language outside the catalogue is English
            self.assertEqual("en", repo.language_for(tmp, "fr"))
            # of a tag the primary language counts
            self.assertEqual("de", repo.language_for(tmp, "de-AT"))
            saved.write_text(json.dumps({"language": "de-CH"}))
            self.assertEqual("de", repo.language_for(tmp))


if __name__ == "__main__":
    unittest.main()

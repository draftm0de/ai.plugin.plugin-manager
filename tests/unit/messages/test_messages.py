"""R26: the functions of the state helper that choose a failure's wording, language and call forms."""

import json
import tempfile
import unittest
from pathlib import Path

from state import messages

from tests.support.bound import (  # puts the scripts on the import path
    PLUGIN,
    Bound,
    rule_context,
    said,
)


class MessagesTests(unittest.TestCase):
    def setUp(self):
        self.context = rule_context()
        self.messages = Bound(messages, self.context)

    def test_a_known_code_is_worded_and_everything_else_says_that_the_cause_is_not_known(self):
        known = said(messages.Failure("no_origin", path="/x"), "en", ctx=self.context)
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

    def test_the_plugin_name_comes_from_the_context(
        self,
    ):  # standards/coding.md: context instead of globals
        for text in (
            self.messages.gate_message("docs", "sync", "en"),
            self.messages.write_declined("en"),
            self.messages.render("setup", "not_configured", {"path": "/Users/demo/plugin.a"}, "en"),
        ):
            self.assertIn("/%s:setup" % PLUGIN, text)
            self.assertNotIn("plugin-manager", text)
        self.assertFalse(hasattr(messages, "PLUGIN"))

    def test_the_language_is_the_requested_one_else_the_saved_one_else_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual("en", self.messages.language_for(tmp))
            self.assertEqual("de", self.messages.language_for(tmp, "de"))
            (Path(tmp) / ".project").mkdir()
            (Path(tmp) / ".project" / "operator.json").write_text(json.dumps({"language": "de"}))
            self.assertEqual("de", self.messages.language_for(tmp))
            self.assertEqual("en", self.messages.language_for(tmp, "en"))
            self.assertEqual(
                "en", self.messages.language_for(tmp, "fr")
            )  # a passed language outside the catalogue is English
            self.assertEqual(
                "de", self.messages.language_for(tmp, "de-AT")
            )  # of a tag the primary language counts
            (Path(tmp) / ".project" / "operator.json").write_text(json.dumps({"language": "de-CH"}))
            self.assertEqual("de", self.messages.language_for(tmp))


if __name__ == "__main__":
    unittest.main()

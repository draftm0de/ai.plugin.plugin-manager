"""R61: the one resolver builds the context from the entry file's location; code callers replace parts with their own data."""

import json
import tempfile
import unittest
from pathlib import Path

import runtime_context
from messages import base as messages

ROOT = Path(__file__).resolve().parents[3]


class Resolve(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.plugin = Path(temporary.name).resolve()
        (self.plugin / "skills/_plugins/plugin-manager/messages").mkdir(
            parents=True
        )  # no folder _shared
        (self.plugin / "skills/demo/scripts").mkdir(parents=True)
        (self.plugin / "plugin.json").write_text(
            json.dumps({"name": "fictional-plugin"})
        )
        self.entry = self.plugin / "skills/demo/scripts/entry.py"

    def test_every_part_comes_from_the_location_of_the_entry_file(self):
        found = runtime_context.resolve(self.entry)
        self.assertEqual(self.plugin / "skills/_shared", found.data)
        self.assertEqual(self.plugin / "skills/_shared/templates", found.templates)
        self.assertEqual(self.plugin, found.plugin_root)
        modules = self.plugin / "skills/_plugins/plugin-manager"
        self.assertEqual(modules / "messages/texts", found.texts.shipped)
        self.assertEqual((modules / "ensure/texts",), found.texts.modules)
        self.assertEqual(
            self.plugin / "skills/_shared/messages/plugin", found.texts.own
        )
        self.assertEqual("fictional-plugin", found.plugin)

    def test_a_code_caller_replaces_parts_but_never_the_code_folders(self):
        other = self.plugin / "elsewhere"
        found = runtime_context.resolve(
            self.entry,
            data=other,
            plugin_root=other / "m",
            texts=messages.Texts(other / "t", None),
            plugin="given",
        )
        self.assertEqual(
            (other, other / "m", other / "t", "given"),
            (found.data, found.plugin_root, found.texts.shipped, found.plugin),
        )

    def test_the_context_carries_no_location_of_shared_scripts(self):
        found = runtime_context.resolve(self.entry)
        self.assertEqual(
            {"data", "templates", "plugin_root", "texts", "plugin"}, set(vars(found))
        )

    def test_the_context_itself_has_no_defaults(self):
        with self.assertRaises(TypeError):
            runtime_context.Context(self.plugin, self.plugin, None)
        with self.assertRaises(TypeError):
            messages.Texts()

    def test_a_failure_text_is_its_code_and_detail_only(self):
        self.assertEqual(
            "no_origin [x]", str(runtime_context.Failure("no_origin", detail="x"))
        )


if __name__ == "__main__":
    unittest.main()

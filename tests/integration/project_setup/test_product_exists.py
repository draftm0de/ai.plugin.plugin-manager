"""R14: an existing root plugin.json is a stop with a finished message and a code; the folder stays unchanged."""

import unittest

from tests.support.project_setup_fixture import RuleSandbox, tree


class ProductExistsTests(unittest.TestCase):
    def setUp(self):
        self.box = RuleSandbox().make()
        self.addCleanup(self.box.close)
        self.p = self.box.project

    def test_existing_plugin_json_stops_with_the_finished_message_and_writes_nothing(self):
        self.box.unconfigure()
        (self.p / "plugin.json").write_text('{"name": "demo-plugin"}')
        before = tree(self.p)
        code, stdout, stderr = self.box.fails("product")
        self.assertEqual(1, code)
        self.assertEqual("", stdout)
        path = str(self.p.resolve() / "plugin.json")
        self.assertEqual(
            "The setup action could not be completed, because the file "
            + path
            + " already exists, so this folder already holds a plugin, "
            "and an existing plugin is not created again. Nothing was changed.\n\n"
            "Please either call /plugin-manager:setup (in Codex: $plugin-manager:setup) for another folder that holds no plugin yet, or, "
            "if the plugin in this folder comes from an earlier run of this setup that stopped before its end, call /plugin-manager:setup "
            "(in Codex: $plugin-manager:setup) for this folder and confirm that when asked. "
            "Then call /plugin-manager:setup (in Codex: $plugin-manager:setup) again.",
            stderr.strip(),
        )
        self.assertEqual(before, tree(self.p))

    def test_existing_marketplace_json_stops_with_its_own_message_and_writes_nothing(self):
        self.box.unconfigure()
        (self.p / "marketplace.json").write_text('{"name": "demo-market"}')
        before = tree(self.p)
        code, stdout, stderr = self.box.fails("product")
        self.assertEqual(1, code)
        self.assertEqual("", stdout)
        path = str(self.p.resolve() / "marketplace.json")
        self.assertEqual(
            "The setup action could not be completed, because the file "
            + path
            + " already exists, so this folder already holds a marketplace, "
            "and a plugin is not created in a marketplace folder. Nothing was changed.\n\n"
            "Please call /plugin-manager:setup (in Codex: $plugin-manager:setup) for another folder that holds no marketplace yet. "
            "Then call /plugin-manager:setup (in Codex: $plugin-manager:setup) again.",
            stderr.strip(),
        )
        self.assertEqual(before, tree(self.p))

    def test_folder_without_plugin_json_passes_and_writes_nothing(self):
        self.box.unconfigure()
        before = tree(self.p)
        code, data, result = self.box.call("product")
        self.assertEqual((0, True), (code, data["ok"]), result.stderr)
        self.assertEqual(before, tree(self.p))


if __name__ == "__main__":
    unittest.main()

"""R41: a marketplace SCOPE.md or AGENTS.md that differs from the managed one is left as it is and needs the decision of the person."""

import json
import unittest

from tests.support.project_setup_fixture import RuleSandbox


class MarketplaceStandardDecisionTests(unittest.TestCase):
    def setUp(self):
        self.box = RuleSandbox().make(name="demo-marketplace", configured=False)
        self.addCleanup(self.box.close)
        self.p = self.box.project
        (self.p / "plugin.json").unlink()
        (self.p / "marketplace.json").write_text(json.dumps({"name": "demo-marketplace"}))
        self.box.configure("demo-marketplace", kind="marketplace", marketplace=None)

    def test_a_differing_scope_and_agents_file_stay_unchanged_and_each_gets_its_decision(self):
        own = {
            "SCOPE.md": b"Own scope of the person.\n",
            "AGENTS.md": b"Own agent rules of the person.\n",
        }
        for name, content in own.items():
            (self.p / name).write_bytes(content)
        self.assertEqual(0, self.box.call("language", "--language", "de")[0])
        self.assertEqual(
            0, self.box.call("setup")[0]
        )  # the skeleton run adds what is missing and keeps the differing files untouched
        code, data, result = self.box.call("status")
        self.assertEqual(0, code, result.stderr)
        self.assertEqual("sync", data["next"])
        self.assertEqual(
            {"SCOPE.md", "AGENTS.md"}, {d["path"] for d in data["sync"]["decisions"]} & set(own)
        )
        for name, content in own.items():
            self.assertEqual(content, (self.p / name).read_bytes())


if __name__ == "__main__":
    unittest.main()

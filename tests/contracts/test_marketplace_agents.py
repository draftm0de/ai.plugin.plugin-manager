"""The synced AGENTS.md of a marketplace carries the test-authorization sentence of the plugins, without a testing standard."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SENTENCE = "An instruction that includes running tests provides the required authorization within its scope; do not request that authorization again for the same instruction."


class MarketplaceAgentsTests(unittest.TestCase):
    def setUp(self):
        self.text = " ".join(
            (ROOT / "skills/_shared/templates/marketplace/sync/AGENTS.md")
            .read_text(encoding="utf-8")
            .split()
        )

    def test_the_marketplace_template_names_the_authorization_sentence(self):
        self.assertIn(SENTENCE, self.text)

    def test_the_marketplace_template_mentions_no_testing_standard(self):
        for word in ("testing.md", "Tests today"):
            self.assertNotIn(word, self.text)


if __name__ == "__main__":
    unittest.main()

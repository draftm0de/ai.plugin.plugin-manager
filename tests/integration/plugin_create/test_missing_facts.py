"""R22: a missing fact stops the call before any write with the code of that fact; the description is no required fact."""

import json
import unittest

from tests.support.workflow_fixture import WorkflowFixture, flow


class MissingFactTests(WorkflowFixture, unittest.TestCase):
    def snapshot(self):
        return {
            str(p): p.read_bytes()
            for base in (self.market, self.plugin)
            for p in base.rglob("*")
            if p.is_file() and ".git" not in p.parts
        }

    def plugin_call(self, root=None, **changes):
        facts = {
            "name": "new-plugin",
            "display_name": "Fictional Plugin",
            "description": "Fictional",
            "author": "Fictional Publisher",
            "languages": ["en"],
            "default_language": "en",
            "license": "deferred",
        }
        return flow.create_plugin(
            root or self.plugin, self.market, skeleton=True, **(facts | changes)
        )

    def test_each_missing_plugin_fact_stops_with_its_code_and_writes_nothing(self):
        cases = {
            "name": ({"name": None}, "invalid_name"),
            "display name": ({"display_name": "  "}, "empty_display_name"),
            "author": ({"author": None}, "facts_missing"),
            "license": ({"license": None}, "license_missing"),
        }
        for label, (changes, code) in cases.items():
            with self.subTest(label):
                before = self.snapshot()
                with self.assertRaises(ValueError) as caught:
                    self.plugin_call(**changes)
                self.assertEqual(code, caught.exception.code)
                self.assertEqual(before, self.snapshot())

    def test_a_missing_author_stops_before_the_clone_creates_the_folder(self):
        target = self.root / "not-cloned-yet"
        with self.assertRaises(ValueError) as caught:
            self.plugin_call(
                root=target,
                name="not-cloned-yet",
                repository="https://example.invalid/nothing",
                author=None,
            )
        self.assertEqual("facts_missing", caught.exception.code)
        self.assertFalse(target.exists())

    def test_each_other_missing_fact_stops_before_the_clone_creates_the_folder(self):
        for label, changes, code in (
            ("name", {"name": None}, "invalid_name"),
            ("display name", {"display_name": "  "}, "empty_display_name"),
            ("license", {"license": None}, "license_missing"),
        ):
            with self.subTest(label):
                target = self.root / ("not-cloned-" + code)
                with self.assertRaises(ValueError) as caught:
                    self.plugin_call(
                        root=target,
                        repository="https://example.invalid/nothing",
                        **({"name": "not-cloned"} | changes),
                    )
                self.assertEqual(code, caught.exception.code)
                self.assertFalse(target.exists())

    def test_missing_documentation_languages_stop_before_the_clone_creates_the_folder(
        self,
    ):  # R14, R22
        for label, changes in (
            ("none given", {"languages": None, "default_language": None}),
            ("empty", {"languages": [], "default_language": None}),
        ):
            with self.subTest(label):
                target = self.root / ("not-cloned-languages-" + label.replace(" ", "-"))
                with self.assertRaises(ValueError) as caught:
                    self.plugin_call(
                        root=target,
                        name="not-cloned",
                        repository="https://example.invalid/nothing",
                        **changes,
                    )
                self.assertIn(
                    caught.exception.code, ("DOCS_LANGUAGES_UNSET", "DOCS_POLICY_INVALID")
                )
                self.assertFalse(target.exists())

    def test_a_missing_description_is_replaced_by_the_default_text_of_the_skeleton(self):
        self.plugin_call(description=None)
        written = json.loads((self.plugin / "plugin.json").read_text(encoding="utf-8"))[
            "description"
        ]
        self.assertEqual("Unimplemented plugin skeleton; domain requirements are pending.", written)

    def test_a_missing_description_is_replaced_by_the_default_text_in_the_operator_language(self):
        self.plugin_call(description=None, message_language="de")
        written = json.loads((self.plugin / "plugin.json").read_text(encoding="utf-8"))[
            "description"
        ]
        self.assertEqual(
            "Nicht umgesetztes Plugin-Gerüst; die fachlichen Anforderungen stehen noch aus.",
            written,
        )

    def test_each_missing_marketplace_fact_stops_with_its_code_and_writes_nothing(self):
        target = self.repo("second-market")
        cases = {
            "name": (None, "Fictional Market", "Fictional Publisher", "invalid_name"),
            "display name": ("second-market", "  ", "Fictional Publisher", "empty_display_name"),
            "owner": ("second-market", "Fictional Market", None, "facts_missing"),
        }
        for label, (*arguments, code) in cases.items():
            with self.subTest(label):
                with self.assertRaises(ValueError) as caught:
                    flow.create_marketplace(target, *arguments)
                self.assertEqual(code, caught.exception.code)
                self.assertEqual([], [p.name for p in target.iterdir() if p.name != ".git"])


if __name__ == "__main__":
    unittest.main()

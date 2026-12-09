"""R32: the convention check finds every code a script raises, however it is written."""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "skills/_shared/scripts/verify"


def load():
    sys.path.insert(0, str(FOLDER))
    try:
        spec = importlib.util.spec_from_file_location(
            "conventions_under_test", FOLDER / "conventions.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(FOLDER))


def codes(text):
    module = load()
    return [found.group(module.CODE_USE_GROUP) for found in module.CODE_USE.finditer(text)]


class CodeUseTests(unittest.TestCase):
    def test_a_single_quoted_code_without_digits_is_found(self):
        self.assertEqual(["NO_ENTRY"], codes("raise Failure('NO_ENTRY', path=x)"))

    def test_a_double_quoted_code_is_found(self):
        self.assertEqual(["NO_ENTRY"], codes('raise Failure("NO_ENTRY", path=x)'))

    def test_a_code_with_digits_is_found_in_both_quotes(self):
        self.assertEqual(
            ["PUSH_2", "CODE_17"], codes("raise Failure('PUSH_2')\nraise failure(\"CODE_17\")")
        )

    def test_the_language_error_and_whitespace_after_the_bracket_are_found(self):
        self.assertEqual(["LANGUAGE_X1"], codes("OperatorLanguageError(\n    'LANGUAGE_X1'"))

    def test_a_variable_or_mismatched_quotes_are_no_code(self):
        self.assertEqual([], codes("raise Failure(code, path=x)\nFailure('A\")"))

    def test_a_code_used_without_a_wording_is_reported(self):
        module = load()
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills/demo").mkdir(parents=True)
            (root / "skills/demo/SKILL.md").write_text("# demo")
            (root / "skills/demo/code.py").write_text(
                "raise Failure(\"NO_ENTRY\")\nraise Failure('HAS_WORDS')\n"
            )
            for language in module.LANGUAGES:
                (root / module.MESSAGES / "base").mkdir(parents=True, exist_ok=True)
                (root / module.MESSAGES / "base" / (language + ".json")).write_text(
                    '{"layout": {}, "failures": {"HAS_WORDS": {"cause": "a", "fix": "b"}}}'
                )
            with self.assertRaises(ValueError) as caught:
                module.conventions(root)
            self.assertEqual(
                [("FAILURE_WORDING_MISSING", "NO_ENTRY", str(root / module.MESSAGES))],
                [
                    (item.code, item.facts["codes"], item.facts["path"])
                    for item in caught.exception.failures
                ],
            )


if __name__ == "__main__":
    unittest.main()

"""The shipped operator-language helper needs the standard library only."""

import ast
import unittest

from tests.support.operator_language_fixture import GENERATOR, HELPER


class HelperSourceTests(unittest.TestCase):
    def test_helper_uses_only_standard_library_without_processes_or_network(self):
        tree_ = ast.parse((GENERATOR / HELPER).read_text())
        imported = {
            n.names[0].name.split(".")[0]
            for n in ast.walk(tree_)
            if isinstance(n, ast.Import)
        }
        imported |= {
            n.module.split(".")[0]
            for n in ast.walk(tree_)
            if isinstance(n, ast.ImportFrom)
        }
        self.assertEqual(
            {"json", "os", "pathlib", "re", "sys", "tempfile", "messages"}, imported
        )  # the delivered module only for failure messages
        source = (GENERATOR / HELPER).read_text()
        for forbidden in (
            "subprocess",
            "socket",
            "urllib",
            "os.system",
            "shell=True",
            "/Users/",
            "scripts/",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()

"""The package built from this checkout holds every template file, those below .plugins/ included: setup of an installed
Plugin Manager can only roll out what is in it."""

import unittest
from pathlib import Path

from tests.support.marketplace_tools import plugin_payload

ROOT = Path(__file__).resolve().parents[2]
# Lies in no template folder that anything reads, and a dot file there is not packaged.
UNUSED = {"skills/_shared/templates/.gitattributes"}


def template_files():
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file()
        and "templates" in path.relative_to(ROOT).parts
        and "__pycache__" not in path.parts
        and path.name != ".DS_Store"
    )


class PackageTests(unittest.TestCase):
    def test_a_built_package_contains_every_template_file_of_the_source(self):
        sources = [name for name in template_files() if name not in UNUSED]
        for variant in (
            "templates/sync/.plugins/",
            "templates/marketplace/sync/.plugins/",
        ):
            self.assertTrue(any(variant in name for name in sources), variant)
        _, portable, claude = plugin_payload.payload(ROOT)
        for host, files in (
            ("claude", claude),
            ("codex", plugin_payload.codex_payload(portable)),
        ):
            with self.subTest(host=host):
                self.assertEqual([], [name for name in sources if name not in files])
                self.assertEqual(
                    [],
                    [
                        name
                        for name in sources
                        if files[name] != (ROOT / name).read_bytes()
                    ],
                )


if __name__ == "__main__":
    unittest.main()

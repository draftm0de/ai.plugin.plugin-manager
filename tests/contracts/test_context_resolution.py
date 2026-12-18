"""R61: the shipped runtime reads its own location only in the entry files and has no default context anywhere."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = [
    path
    for path in sorted((ROOT / "skills").rglob("*.py"))
    if "templates" not in path.relative_to(ROOT / "skills").parts
]
ENTRY_FILES = {
    "skills/_plugins/plugin-manager/run.py",
    "skills/_plugins/plugin-manager/plugin_manager/paths.py",
    "skills/_plugins/plugin-manager/plugin_manager/context.py",
    "skills/setup/scripts/setup_state.py",
    "skills/setup/scripts/create.py",
    "skills/modify/scripts/modify.py",
    "skills/skill/scripts/skill.py",
    "skills/_shared/scripts/documentation.py",
    "skills/_shared/scripts/operator_language.py",
    "skills/_plugins/plugin-manager/messages/base.py",
    "skills/_plugins/plugin-manager/ensure/ensure.py",
    "skills/_shared/scripts/verify/structure.py",
    "skills/_shared/scripts/verify/docs.py",
    "skills/_shared/scripts/verify/metadata.py",
    "skills/_shared/scripts/marketplace/marketplace.py",
    "skills/_shared/scripts/marketplace/local_plugins.py",
}
CONTEXT_NAMES = {
    "ctx",
    "context",
    "shared",
    "locations",
    "texts",
    "source_root",
    "plugin_root",
    "scripts_root",
    "plugin",
    "templates",
    "data",
    "managed",
}
OPTIONS = ("context", "locations", "source-root", "plugin-root", "texts", "--plugin")


def tree(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


class ContextResolution(unittest.TestCase):
    def test_only_the_entry_files_read_their_own_location(self):
        readers = {
            path.relative_to(ROOT).as_posix()
            for path in RUNTIME
            if any(
                isinstance(node, ast.Name) and node.id == "__file__"
                for node in ast.walk(tree(path))
            )
        }
        self.assertEqual(set(), readers - ENTRY_FILES)

    def test_no_runtime_module_takes_a_scripts_location_from_the_context(self):
        found = [
            f"{path.relative_to(ROOT)}:{node.lineno}"
            for path in RUNTIME
            for node in ast.walk(tree(path))
            if isinstance(node, ast.Attribute)
            and node.attr in ("scripts", "setup_scripts", "scripts_root")
        ]
        self.assertEqual(
            [], found
        )  # shared scripts are code, never part of the context (coding.md)

    def test_a_location_read_at_module_level_names_no_other_skill_folder(self):
        # an entry file that other modules import must not put another skill's folder on the path just by being imported
        found = []
        for path in RUNTIME:
            for node in tree(path).body:
                if isinstance(node, ast.If) or not any(
                    isinstance(n, ast.Name) and n.id == "__file__" for n in ast.walk(node)
                ):
                    continue  # the `if __name__ == '__main__'` block of an entry file runs only when it is the entry
                found += [
                    f"{path.relative_to(ROOT)}:{node.lineno} {n.value}"
                    for n in ast.walk(node)
                    if isinstance(n, ast.Constant)
                    and isinstance(n.value, str)
                    and "scripts" in n.value
                    and n.value != "_shared/scripts"  # a shared folder, no skill's own
                ]
        self.assertEqual([], found)

    def test_every_entry_file_exists(self):
        for relative in ENTRY_FILES:
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_no_function_has_a_default_for_the_context_or_a_part_of_it(self):
        found = []
        for path in RUNTIME:
            for node in ast.walk(tree(path)):
                if (
                    isinstance(node, ast.FunctionDef) and node.name != "resolve"
                ):  # the one place that finds the parts
                    positional = node.args.posonlyargs + node.args.args
                    pairs = list(
                        zip(
                            positional[len(positional) - len(node.args.defaults) :],
                            node.args.defaults,
                        )
                    )
                    pairs += [
                        (arg, default)
                        for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults)
                        if default is not None
                    ]
                    found += [
                        f"{path.relative_to(ROOT)}:{node.name} {arg.arg}"
                        for arg, _ in pairs
                        if arg.arg in CONTEXT_NAMES
                    ]
        self.assertEqual([], found)

    def test_no_command_line_has_an_option_for_the_context(self):
        found = []
        for path in RUNTIME:
            for node in ast.walk(tree(path)):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "add_argument":
                    found += [
                        (path.name, arg.value)
                        for arg in node.args
                        if isinstance(arg, ast.Constant)
                        and isinstance(arg.value, str)
                        and any(option in arg.value for option in OPTIONS)
                    ]
        self.assertEqual([], found)


if __name__ == "__main__":
    unittest.main()

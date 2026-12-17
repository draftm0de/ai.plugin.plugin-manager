"""R64: setup starts a new plugin or marketplace with few files; fictional repositories only."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support.standard import refers_to_standard

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
CREATE = ROOT / "skills/setup/scripts/create.py"
STRUCTURE = ROOT / "skills/_shared/scripts/verify/structure.py"
ENSURE = ROOT / "skills/_plugins/plugin-manager/ensure/ensure.py"

PLUGIN = (
    "--name",
    "fictional-plugin",
    "--display-name",
    "Fictional Plugin",
    "--publisher",
    "Fictional Publisher",
    "--skill",
    "greet",
    "--skill-description",
    "Greets the person.",
)
MARKET = (
    "--name",
    "fictional-market",
    "--display-name",
    "Fictional Market",
    "--publisher",
    "Fictional Publisher",
)


def files(root):
    return sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    )


def snapshot(*roots):
    return {str(root / name): (root / name).read_bytes() for root in roots for name in files(root)}


def data(path):
    return json.loads(path.read_text(encoding="utf-8"))


class NewRepositoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def repo(self, name, origin=True):
        path = self.root / name
        path.mkdir()
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        if origin:
            address = f"https://github.com/example/{name}.git"
            subprocess.run(["git", "-C", str(path), "remote", "add", "origin", address], check=True)
        return path

    def run_create(self, what, root, *args):
        return subprocess.run(
            [sys.executable, "-B", str(CREATE), what, "--root", str(root), *args]
            + ["--message-language", "en"],
            capture_output=True,
            text=True,
            check=False,
        )

    def create(self, what, root, *args):
        result = self.run_create(what, root, *args)
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def assert_valid(self, root):
        result = subprocess.run(
            [sys.executable, "-B", str(STRUCTURE), "--source", str(root)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)

    def test_a_new_plugin_has_only_what_the_hosts_need_and_passes_the_structure_check(
        self,
    ):
        plugin = self.repo("fictional-plugin")
        self.create("plugin", plugin, *PLUGIN)
        self.assertEqual(
            [
                ".claude-plugin/plugin.json",
                ".gitignore",
                "plugin.json",
                "skills/_shared/references/style.md",
                "skills/greet/SKILL.md",
            ],
            files(plugin),
        )
        manifest = data(plugin / "plugin.json")
        self.assertEqual("https://github.com/example/fictional-plugin", manifest["repository"])
        self.assertNotIn("io.draftmode.marketplace", manifest["extensions"])
        self.assertIn("/fictional-plugin:greet", (plugin / "skills/greet/SKILL.md").read_text())
        self.assert_valid(plugin)

    def test_the_first_skill_may_be_left_for_later(self):
        plugin = self.repo("fictional-plugin")
        self.create("plugin", plugin, *PLUGIN[:6])
        self.assertEqual(
            [
                ".claude-plugin/plugin.json",
                ".gitignore",
                "plugin.json",
                "skills/_shared/references/style.md",
            ],
            files(plugin),
        )
        self.assert_valid(plugin)

    def test_a_new_plugin_gets_the_standard_from_the_source_with_and_without_a_first_skill(self):
        source = (ROOT / "skills/_shared/references/style.md").read_bytes()
        for label, args in (("with-skill", PLUGIN), ("no-skill", PLUGIN[:6])):
            with self.subTest(label):
                plugin = self.repo(label)
                self.create("plugin", plugin, *args)
                self.assertEqual(
                    source, (plugin / "skills/_shared/references/style.md").read_bytes()
                )
                self.assertFalse((plugin / "skills/_plugins").exists())

    def test_a_new_plugin_holds_no_module_and_ensure_lists_none_for_it(self):
        plugin = self.repo("fictional-plugin")
        self.create("plugin", plugin, *PLUGIN)
        found = files(plugin)
        self.assertIn("skills/_shared/references/style.md", found)
        self.assertIn("skills/greet/SKILL.md", found)
        for module in ("ensure", "messages"):
            self.assertFalse((plugin / "skills/_plugins/plugin-manager" / module).exists())
        self.assertFalse((plugin / "skills/_plugins").exists())
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ENSURE),
                "--skill",
                "setup",
                "--target",
                str(plugin),
                "--message-language",
                "en",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual((0, ""), (result.returncode, result.stderr))
        listed = result.stdout.splitlines()
        self.assertTrue(listed)  # the rules, make targets and the like are still brought
        self.assertEqual([], [line for line in listed if "skills/_plugins" in line])
        self.assertEqual([], [line for line in listed if line.endswith("rules/messages.md")])
        self.assertEqual([], [line for line in listed if line.endswith("style.md")])  # equal

    def test_the_first_skill_refers_to_the_standard_under_read_first(self):
        plugin = self.repo("fictional-plugin")
        self.create("plugin", plugin, *PLUGIN)
        self.assertTrue(refers_to_standard((plugin / "skills/greet/SKILL.md").read_text()))

    def test_a_new_marketplace_has_no_plugins_and_passes_the_structure_check(self):
        market = self.repo("fictional-market")
        self.create("marketplace", market, *MARKET)
        self.assertEqual(
            [
                ".agents/plugins/marketplace.json",
                ".claude-plugin/marketplace.json",
                ".gitignore",
                "marketplace.json",
            ],
            files(market),
        )
        self.assertEqual([], data(market / "marketplace.json")["plugins"])
        self.assert_valid(market)

    def test_a_new_plugin_is_listed_in_the_given_marketplace_and_names_it(self):
        market, plugin = self.repo("fictional-market"), self.repo("fictional-plugin")
        self.create("marketplace", market, *MARKET)
        self.create("plugin", plugin, *PLUGIN, "--marketplace", str(market))
        self.assertEqual(
            {
                "name": "fictional-market",
                "url": "https://github.com/example/fictional-market",
            },
            data(plugin / "plugin.json")["extensions"]["io.draftmode.marketplace"],
        )
        self.assertEqual(
            ["fictional-plugin"],
            [entry["name"] for entry in data(market / "marketplace.json")["plugins"]],
        )
        self.assertEqual(
            {"fictional-plugin": "../fictional-plugin"},
            data(market / ".local/marketplace.json")["sources"],
        )
        self.assertFalse((plugin / ".project").exists())
        self.assert_valid(market)
        self.assert_valid(plugin)

    def test_a_name_the_marketplace_already_lists_is_refused_before_any_write(self):
        market, first = self.repo("fictional-market"), self.repo("fictional-plugin")
        self.create("marketplace", market, *MARKET)
        self.create("plugin", first, *PLUGIN, "--marketplace", str(market))
        second = self.repo("second")
        before = snapshot(market, second)
        result = self.run_create("plugin", second, *PLUGIN, "--marketplace", str(market))
        self.assertEqual(1, result.returncode)
        self.assertEqual(before, snapshot(market, second))

    def test_refused_targets_and_values_write_nothing(self):
        plain = self.repo("no-origin", origin=False)
        existing = self.repo("existing")
        (existing / "plugin.json").write_text("{}\n")
        differs = self.repo("differs")
        (differs / ".claude-plugin").mkdir()
        (differs / ".claude-plugin/plugin.json").write_text("{}\n")
        empty = self.repo("empty")
        wrong_name = ("--name", "Not Valid", *PLUGIN[2:])
        for label, root, args in (
            ("no origin", plain, PLUGIN),
            ("a plugin is there", existing, PLUGIN),
            ("another file is there", differs, PLUGIN),
            ("an invalid name", empty, wrong_name),
            ("no marketplace there", empty, (*PLUGIN, "--marketplace", str(plain))),
            ("a fact is missing", empty, PLUGIN[:4]),
            ("a skill without description", empty, PLUGIN[:8]),
        ):
            with self.subTest(label):
                before = snapshot(root)
                result = self.run_create("plugin", root, *args)
                self.assertEqual(1, result.returncode, result.stdout)
                self.assertIn("/plugin-manager:setup", result.stderr)
                self.assertEqual(before, snapshot(root))

    def test_check_writes_nothing(self):
        empty = self.repo("empty")
        self.assertEqual(
            "https://github.com/example/empty",
            self.create("check", empty)["repository"],
        )
        self.assertEqual([], files(empty))


if __name__ == "__main__":
    unittest.main()

"""R51: one script per check; make, CI and the pre-commit hook call the same ones; the copies are identical."""

import re
import unittest
from pathlib import Path

from verify import hashes

ROOT = Path(__file__).resolve().parents[3]

TEMPLATES = ROOT / "skills/_shared/templates"
CHECKS = {
    "plugin": ["structure", "standards", "conventions", "docs", "hashes"],
    "marketplace": ["structure", "standards", "docs"],
}


def called(path):
    return re.findall(r"scripts/verify/(\w+)\.py", path.read_text(encoding="utf-8"))


class CheckScripts(unittest.TestCase):
    def test_make_ci_and_pre_commit_call_the_same_checks_of_their_kind(self):
        for kind, names in CHECKS.items():
            base = TEMPLATES / kind / "sync"
            with self.subTest(kind=kind):
                self.assertEqual(names, called(base / "Makefile"))
                self.assertEqual(names, called(base / ".github/workflows/dm-verify.yml"))
        self.assertEqual(CHECKS["plugin"], called(TEMPLATES / "plugin/sync/githooks/pre-commit"))

    def test_the_verify_skill_lists_the_same_checks_with_standards_check_for_standards(self):  # R51
        text = (ROOT / "skills/verify/SKILL.md").read_text(encoding="utf-8")
        rows = re.findall(
            r"^\| `\.\./_shared/scripts/(?:verify/)?(\w+)\.py` [^|]*\| ([^|]+) \|$", text, re.M
        )
        expected = {
            (name if name != "standards" else "standards_check"): (
                "plugin and marketplace" if name in CHECKS["marketplace"] else "plugin"
            )
            for name in CHECKS["plugin"]
        }
        self.assertEqual(
            len(expected), len(rows)
        )  # every check is named once; the order of the table is not part of the requirement
        self.assertEqual(expected, {name: kind.strip() for name, kind in rows})

    def test_the_ci_runs_the_tests_and_the_host_check_directly_and_without_make(self):  # R44
        host = {
            "plugin": "python3 -B scripts/plugin.py check",
            "marketplace": "python3 -B scripts/marketplace.py check",
        }
        for kind in CHECKS:
            workflow = (TEMPLATES / kind / "sync/.github/workflows/dm-verify.yml").read_text(
                encoding="utf-8"
            )
            steps = re.findall(r"^\s*- run: (.+)$", workflow, re.M)
            with self.subTest(kind=kind):
                self.assertIn("python3 -B scripts/run_tests.py", steps)
                self.assertIn(host[kind], steps)
                self.assertEqual(
                    [], [step for step in steps if not step.startswith("python3 -B scripts/")]
                )
                self.assertNotRegex(workflow, r"\bmake\b")

    def test_every_delivered_script_is_identical_to_the_manager_runtime(self):
        for kind in CHECKS:
            folder = TEMPLATES / kind / "sync/scripts/verify"
            names = sorted(p.name for p in folder.glob("*.py"))
            self.assertEqual(sorted(n + ".py" for n in CHECKS[kind] + ["common"]), names)
            for name in names:
                runtime = (ROOT / "skills/_shared/scripts/verify" / name).read_bytes()
                with self.subTest(kind=kind, script=name):
                    self.assertEqual(runtime, (folder / name).read_bytes())
                    self.assertEqual(runtime, (ROOT / "scripts/verify" / name).read_bytes())
        self.assertEqual(
            (ROOT / "scripts/build_hashes.py").read_bytes(),
            (TEMPLATES / "plugin/sync/scripts/build_hashes.py").read_bytes(),
        )

    def test_no_check_script_names_the_plugin_that_manages_the_repository(
        self,
    ):  # R61: the name comes from the texts, never from the code
        for path in sorted((ROOT / "skills/_shared/scripts/verify").glob("*.py")):
            with self.subTest(script=path.name):
                self.assertNotIn("plugin-manager", path.read_text(encoding="utf-8"))

    def test_the_hash_files_of_the_manager_fit(self):
        self.assertEqual([], hashes.check(ROOT))


if __name__ == "__main__":
    unittest.main()

"""End-to-end creation/configuration using fictional repositories and isolated hosts."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import messages_base

from tests.support.bound import SCRIPTS
from tests.support.delivery import verify
from tests.support.delivery import workflows as flow
from tests.support.workflow_fixture import WorkflowFixture

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


class PluginCreateWorkflowTests(WorkflowFixture, unittest.TestCase):
    def test_generated_operator_language_persists_per_project(self):
        self.create()
        helper = self.plugin / "skills/_shared/scripts/operator_language.py"
        spec = importlib.util.spec_from_file_location("generated_operator_language", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        first = self.root / "consumer-one"
        first.mkdir()
        second = self.root / "consumer-two"
        second.mkdir()
        self.assertTrue(module.preference(first)["needs_choice"])
        self.assertFalse((first / ".project").exists())
        module.preference(first, "de")
        self.assertEqual("de", module.preference(first)["operator_language"])
        self.assertTrue(module.preference(second)["needs_choice"])
        module.preference(first, "en")
        self.assertEqual("en", module.preference(first)["operator_language"])
        path = first / ".project/operator.json"
        for invalid in ("{", '{"version": 2, "language": "de"}', '{"version": 1, "language": ""}'):
            path.write_text(invalid)
            with self.assertRaises(ValueError):
                module.preference(first, "de")
            self.assertEqual(invalid, path.read_text())
        path.unlink()
        path.symlink_to(second / "untouched")
        with self.assertRaises(ValueError):
            module.preference(first, "de")
        self.assertFalse((second / "untouched").exists())
        self.assertIn(
            "../_shared/references/operator-language.md",
            (self.plugin / "skills/new-plugin/SKILL.md").read_text(),
        )

    def test_repeated_creation_precedes_license_validation_and_preserves_repositories(self):
        self.create()
        (self.plugin / "LICENSE").write_text("Existing fictional license; do not overwrite.\n")

        def snapshot():
            return {
                str(p): p.read_bytes()
                for root in (self.plugin, self.market)
                for p in root.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(root).parts
            }

        before = snapshot()
        for mode in ({"skeleton": True}, {}):
            for inputs in (
                {},
                {"license": "deferred"},
                {"license": "MIT"},
                {"license": "MIT", "license_file": self.root / "missing-license"},
            ):
                with (
                    self.subTest(mode=mode, inputs=inputs),
                    patch("licensing.plan") as license_plan,
                ):
                    with self.assertRaisesRegex(ValueError, "Product already exists"):
                        flow.create_plugin(self.plugin, self.market, **mode, **inputs)
                    license_plan.assert_not_called()
                    self.assertEqual(before, snapshot())

    def test_cli_existing_target_is_detected_without_license_arguments(self):
        self.create()
        before = (
            (self.plugin / "plugin.json").read_bytes(),
            (self.market / "marketplace.json").read_bytes(),
        )
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "workflows.py"),
                "create",
                "--kind",
                "plugin",
                "--root",
                str(self.plugin),
                "--marketplace",
                str(self.market),
                "--skeleton",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("already exists, so this folder already holds a plugin", result.stderr)
        self.assertNotIn("required", result.stderr)
        self.assertEqual(
            before,
            (
                (self.plugin / "plugin.json").read_bytes(),
                (self.market / "marketplace.json").read_bytes(),
            ),
        )

    def test_cli_new_target_still_requires_explicit_license(self):
        before = (self.market / "marketplace.json").read_bytes()
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "workflows.py"),
                "create",
                "--kind",
                "plugin",
                "--root",
                str(self.plugin),
                "--marketplace",
                str(self.market),
                "--skeleton",
                "--name",
                "new-plugin",
                "--display-name",
                "Fictional Plugin",
                "--author",
                "Fixture",
                "--languages",
                "en",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("because no license is chosen yet", result.stderr)
        self.assertFalse((self.plugin / "plugin.json").exists())
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())

    def test_old_host_layout_rejected_before_creating_plugin(self):
        for relative in (
            ".claude/skills",
            ".agents/skills",
            ".claude-plugin/marketplace.json",
            ".agents/plugins/marketplace.json",
            ".codex-plugin/marketplace.json",
        ):
            path = self.plugin / relative
            path.mkdir(parents=True)
            (path / "existing.txt").write_text("preserve this source")
            before = {
                str(p): p.read_bytes()
                for base in (self.plugin, self.market)
                for p in base.rglob("*")
                if p.is_file()
            }
            with self.assertRaisesRegex(ValueError, "Unsupported host-local"):
                self.create()
            self.assertEqual(
                before,
                {
                    str(p): p.read_bytes()
                    for base in (self.plugin, self.market)
                    for p in base.rglob("*")
                    if p.is_file()
                },
            )
            (path / "existing.txt").unlink()
            path.rmdir()

    def test_existing_architecture_conflict_rejected_without_changes(self):
        (self.plugin / "docs").mkdir()
        (self.plugin / "docs/architecture.md").write_text("Conflicting project rules")
        before = {
            str(p): p.read_bytes()
            for base in (self.plugin, self.market)
            for p in base.rglob("*")
            if p.is_file()
        }
        with self.assertRaises(ValueError) as caught:
            self.create()
        self.assertEqual("existing_differs", caught.exception.code)
        self.assertEqual(
            before,
            {
                str(p): p.read_bytes()
                for base in (self.plugin, self.market)
                for p in base.rglob("*")
                if p.is_file()
            },
        )

    def test_an_existing_page_under_docs_other_than_the_three_named_is_kept_and_stops_nothing(
        self,
    ):  # R4, R17
        (self.plugin / "docs").mkdir()
        page = self.plugin / "docs/notes.md"
        page.write_bytes(b"# Fictional notes of the person\n\n{{PLACEHOLDER}}\n")
        before = page.read_bytes()
        self.create()
        self.assertTrue((self.plugin / "plugin.json").is_file())
        self.assertEqual(before, page.read_bytes())

    def test_boolean_documentation_schema_rejected_before_creation(self):
        (self.plugin / "docs").mkdir()
        (self.plugin / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": True,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        before = {
            str(p): p.read_bytes()
            for base in (self.plugin, self.market)
            for p in base.rglob("*")
            if p.is_file()
        }
        with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
            self.create()
        self.assertEqual(
            before,
            {
                str(p): p.read_bytes()
                for base in (self.plugin, self.market)
                for p in base.rglob("*")
                if p.is_file()
            },
        )

    def test_create_rejects_existing_invalid_documentation_policy_before_writes(self):
        docs = self.plugin / "docs"
        docs.mkdir()
        (docs / "documentation.json").write_text('{"schema_version":1}')
        before = {
            str(p): p.read_bytes()
            for base in (self.plugin, self.market)
            for p in base.rglob("*")
            if p.is_file()
        }
        with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
            self.create()
        self.assertEqual(
            before,
            {
                str(p): p.read_bytes()
                for base in (self.plugin, self.market)
                for p in base.rglob("*")
                if p.is_file()
            },
        )

    def test_collisions_and_wrong_origins_preserve_files(self):
        (self.plugin / "CUSTOM.AGENTS.md").write_text(
            "personal rules"
        )  # a seeded file of the plugin: still a strict collision
        before = (self.market / "marketplace.json").read_bytes()
        with self.assertRaises(ValueError) as caught:
            self.create()
        self.assertEqual("existing_differs", caught.exception.code)
        self.assertFalse((self.plugin / "plugin.json").exists())
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())
        with self.assertRaises(TypeError):  # a marketplace has no repository of its own to supply
            flow.create_marketplace(self.market, repository="https://github.com/example/wrong")

    def test_existing_common_skeleton_file_is_neither_judged_nor_replaced(self):
        (self.plugin / "scripts").mkdir()
        (self.plugin / "scripts/plugin.py").write_text("personal tooling")
        result = self.create()
        self.assertEqual(
            "personal tooling", (self.plugin / "scripts/plugin.py").read_text()
        )  # left to the skeleton and sync flows
        self.assertTrue((self.plugin / "plugin.json").exists())
        self.assertTrue(
            (self.plugin / "scripts/verify/structure.py").exists()
        )  # missing common files are still created
        self.assertEqual("skeleton", result["implementation_status"])

    def test_clone_missing_checkout_and_no_remote_creation(self):
        destination = self.root / "cloned"
        remote = self.root / "fixture.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        # A command-scoped Git rewrite exercises real clone without any network.
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + remote.as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/cloned.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with patch.dict(os.environ, env):
            flow.create_plugin(
                destination,
                self.market,
                skeleton=True,
                name="cloned",
                display_name="Fictional",
                description="Fixture",
                repository="https://github.com/example/cloned",
                author="Fixture",
                languages=["en"],
                license="deferred",
            )
        self.assertTrue((destination / ".git").is_dir())
        self.assertTrue(verify.verify(destination)["valid"])
        self.assertEqual(
            "https://github.com/example/cloned.git",
            subprocess.check_output(
                ["git", "-C", str(destination), "remote", "get-url", "origin"], text=True
            ).strip(),
        )

    def test_a_clone_that_fails_stops_with_its_own_code_and_creates_nothing(self):
        destination = self.root / "not-cloned"
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + (self.root / "absent.git").as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/absent.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(ValueError) as caught:
                flow.create_plugin(
                    destination,
                    self.market,
                    skeleton=True,
                    name="absent",
                    display_name="Fictional",
                    description="Fixture",
                    repository="https://github.com/example/absent",
                    author="Fixture",
                    languages=["en"],
                    license="deferred",
                )
        self.assertEqual("clone_failed", caught.exception.code)
        self.assertFalse(destination.exists())

    def test_a_clone_that_fails_takes_back_the_parent_folders_it_created(
        self,
    ):  # R26: nothing was changed
        (self.root / "kept").mkdir()
        destination = self.root / "kept/absent-parent/inner/not-cloned"
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + (self.root / "absent.git").as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/absent.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(ValueError) as caught:
                flow.create_plugin(
                    destination,
                    self.market,
                    skeleton=True,
                    name="absent",
                    display_name="Fictional",
                    description="Fixture",
                    repository="https://github.com/example/absent",
                    author="Fixture",
                    languages=["en"],
                    license="deferred",
                )
        self.assertEqual("clone_failed", caught.exception.code)
        self.assertEqual(
            [], list((self.root / "kept").iterdir())
        )  # the folder that existed before stays
        said = messages_base.failure_message(
            flow.ctx.texts, caught.exception, "en", flow.ctx.plugin, "setup"
        )
        self.assertTrue(said.split("\n\n")[0].endswith("Nothing was changed."), said)

    def test_a_check_that_fails_after_the_creation_says_that_the_files_were_created(self):  # R26
        with patch("verify.verify", side_effect=flow.failure("wrong_type", path=self.plugin)):
            result = self.create()
        self.assertEqual("needs_attention", result["checks"]["status"])
        first = result["checks"]["plugin"]["error"].split("\n\n")[0]
        self.assertTrue(
            first.endswith("The files of the new plugin were created.")
            or first.endswith("Die Dateien des neuen Plugins wurden angelegt."),
            first,
        )

    def test_a_license_file_of_the_cloned_remote_conflicts_before_any_write(self):
        remote = self.root / "licensed.git"
        seed = self.root / "seed"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        subprocess.run(["git", "init", "-q", str(seed)], check=True)
        (seed / "LICENSE").write_text("Fictional license text\n")
        git = [
            "git",
            "-C",
            str(seed),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
        ]
        subprocess.run(git + ["add", "LICENSE"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "license"], check=True)
        subprocess.run(
            ["git", "-C", str(seed), "push", "-q", str(remote), "HEAD:refs/heads/main"], check=True
        )
        subprocess.run(
            ["git", "-C", str(remote), "symbolic-ref", "HEAD", "refs/heads/main"], check=True
        )
        destination = self.root / "licensed"
        market_before = {p.name: p.read_bytes() for p in self.market.iterdir() if p.is_file()}
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + remote.as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/licensed.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(Exception) as caught:
                flow.create_plugin(
                    destination,
                    self.market,
                    skeleton=True,
                    name="licensed",
                    display_name="Fictional",
                    description="Fixture",
                    repository="https://github.com/example/licensed",
                    author="Fixture",
                    languages=["en"],
                    license="deferred",
                )
        self.assertEqual("license_conflict", caught.exception.code)
        self.assertFalse((destination / "plugin.json").exists())
        self.assertEqual(
            market_before, {p.name: p.read_bytes() for p in self.market.iterdir() if p.is_file()}
        )

    def test_a_stop_after_the_clone_says_that_the_clone_stays(self):
        remote = self.root / "stopped.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        destination = self.root / "stopped"
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + remote.as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/stopped.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        for error, code in (
            (flow.failure("existing_differs", path=destination), "existing_differs"),
            (KeyError("fictional"), "UNKNOWN"),
        ):
            with (
                self.subTest(code=code),
                patch.dict(os.environ, env),
                patch.object(flow.wrapped, "git_repository", side_effect=error),
            ):
                with self.assertRaises(ValueError) as caught:
                    flow.create_plugin(
                        destination,
                        self.market,
                        skeleton=True,
                        name="stopped",
                        display_name="Fictional",
                        description="Fixture",
                        repository="https://github.com/example/stopped",
                        author="Fixture",
                        languages=["en"],
                        license="deferred",
                    )
                self.assertEqual(
                    (code, "cloned"), (caught.exception.code, caught.exception.facts["changed"])
                )
                said = messages_base.failure_message(
                    flow.ctx.texts, caught.exception, "en", flow.ctx.plugin, "setup"
                )
                self.assertIn(
                    "The repository was cloned into the folder you named for the plugin, and this clone stays there.",
                    said.split("\n\n")[0],
                )
                self.assertTrue((destination / ".git").is_dir())
            shutil.rmtree(destination)

    def test_an_unexpected_error_while_writing_after_the_clone_says_that_the_change_is_not_known(
        self,
    ):
        remote = self.root / "writing.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        destination = self.root / "writing"
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + remote.as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/writing.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with (
            patch.dict(os.environ, env),
            patch.object(flow.wrapped, "apply", side_effect=OSError("fictional")),
        ):
            with self.assertRaises(ValueError) as caught:
                flow.create_plugin(
                    destination,
                    self.market,
                    skeleton=True,
                    name="writing",
                    display_name="Fictional",
                    description="Fixture",
                    repository="https://github.com/example/writing",
                    author="Fixture",
                    languages=["en"],
                    license="deferred",
                )
        for language, sentence in (
            (
                "en",
                "The repository was cloned into the folder you named for the plugin, and whether anything else was changed is not known.",
            ),
            ("de", "geklont, und ob darüber hinaus etwas geändert wurde, ist nicht bekannt."),
        ):
            said = messages_base.failure_message(
                flow.ctx.texts, caught.exception, language, flow.ctx.plugin, "setup"
            )
            self.assertTrue(said.split("\n\n")[0].endswith(sentence), said)

    def test_a_product_of_the_cloned_remote_is_refused_before_its_license_conflict(self):
        remote = self.root / "product.git"
        seed = self.root / "seed-product"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        subprocess.run(["git", "init", "-q", str(seed)], check=True)
        (seed / "plugin.json").write_text("{}\n")
        (seed / "LICENSE").write_text("Fictional license text\n")
        git = [
            "git",
            "-C",
            str(seed),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
        ]
        subprocess.run(git + ["add", "plugin.json", "LICENSE"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "product"], check=True)
        subprocess.run(
            ["git", "-C", str(seed), "push", "-q", str(remote), "HEAD:refs/heads/main"], check=True
        )
        subprocess.run(
            ["git", "-C", str(remote), "symbolic-ref", "HEAD", "refs/heads/main"], check=True
        )
        destination = self.root / "product"
        env = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url." + remote.as_uri() + ".insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/example/product.git",
            "GIT_CONFIG_KEY_1": "protocol.file.allow",
            "GIT_CONFIG_VALUE_1": "always",
        }
        with patch.dict(os.environ, env):
            with self.assertRaises(Exception) as caught:
                flow.create_plugin(
                    destination,
                    self.market,
                    skeleton=True,
                    name="product",
                    display_name="Fictional",
                    description="Fixture",
                    repository="https://github.com/example/product",
                    author="Fixture",
                    languages=["en"],
                    license="deferred",
                )
        self.assertEqual("product_exists", caught.exception.code)

    def test_create_preserves_symlinks_and_missing_facts_fail(self):
        (self.plugin / "scripts").symlink_to(self.source, target_is_directory=True)
        before = {p.name: p.read_bytes() for p in self.source.iterdir()}
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.create()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.source.iterdir()})
        self.assertFalse((self.plugin / "plugin.json").exists())
        with self.assertRaisesRegex(ValueError, "Display name"):
            flow.create_plugin(
                self.plugin,
                self.market,
                skeleton=True,
                name="new-plugin",
                author="Fixture",
                description="Fixture",
                languages=["en"],
                license="deferred",
            )

    def test_nested_ignore_conflict_blocks_plugin_creation_before_writes(self):
        before = (self.market / "marketplace.json").read_bytes()
        # plugin side: the machine path of the one marketplace (local.json) must stay ignored
        (self.plugin / ".gitignore").write_text(
            "/.project/plugins/*/local.json\n!/.project/plugins/*/local.json\n"
        )
        with self.assertRaisesRegex(ValueError, "Ineffective Git ignore"):
            self.create()
        self.assertFalse((self.plugin / "plugin.json").exists())
        self.assertFalse((self.plugin / ".project").exists())
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())
        # marketplace side: .local/marketplace.json (checkouts of the plugins) must stay ignored
        (self.plugin / ".gitignore").unlink()
        (self.market / ".gitignore").write_text(".local/\n!.local/\n.local/*\n")
        (self.market / ".local").mkdir()
        (self.market / ".local/.gitignore").write_text("!marketplace.json\n")
        with self.assertRaisesRegex(ValueError, "Ineffective Git ignore"):
            self.create()
        self.assertFalse((self.plugin / "plugin.json").exists())
        self.assertFalse((self.plugin / ".project").exists())
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())

    def test_generated_repositories_use_layered_test_commands(self):
        self.create()
        for repository, count in (
            (self.plugin, 7),
            (self.market, 19),
        ):  # managed tests: 5 operator-language (plugin), 18 marketplace scripts (R40); the rest is structure
            result = subprocess.run(
                ["make", "test", "TEST_GROUP="], cwd=repository, capture_output=True, text=True
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Ran " + str(count) + " test", result.stderr)
            self.assertTrue((repository / "tests/contracts/test_structure.py").is_file())
            self.assertFalse((repository / "tests/test_structure.py").exists())

    def test_confirmed_inputs_create_skeleton_and_association_without_commit(self):
        source_bytes = (self.source / "SKILL.md").read_bytes()
        result = self.create()
        self.assertFalse(result["published"])
        self.assertIn("Confirm SCOPE.md", result["next"])
        manifest = json.loads((self.plugin / "plugin.json").read_text())
        self.assertEqual("new-plugin", manifest["name"])
        self.assertEqual(
            "Fictional Plugin", manifest["extensions"]["com.openai"]["interface"]["displayName"]
        )
        self.assertEqual("https://github.com/example/new-plugin", manifest["repository"])
        self.assertEqual(source_bytes, (self.source / "SKILL.md").read_bytes())
        self.assertIn(
            "plugin-skeleton: unimplemented",
            (self.plugin / "skills/new-plugin/SKILL.md").read_text(),
        )
        for relative in (
            "README.md",
            "README.en.md",
            "docs/documentation.json",
            "docs/style.md",  # R38: the style page is seeded
            ".claude-plugin/plugin.json",
            "scripts/run_tests.py",
            "tests/contracts/test_structure.py",
        ):
            self.assertTrue((self.plugin / relative).is_file(), relative)
        config = json.loads((self.market / "marketplace.json").read_text())
        self.assertEqual("new-plugin", config["plugins"][0]["name"])
        self.assertEqual(
            "https://github.com/example/new-plugin.git", config["plugins"][0]["repository"]
        )
        for repository in (self.plugin, self.market):
            report = verify.verify(repository)
            self.assertTrue(report["structure_valid"], report)
            self.assertTrue(report["local_development"]["complete"], report)
            self.assertNotEqual(
                0,
                subprocess.run(
                    ["git", "-C", str(repository), "rev-parse", "--verify", "HEAD"],
                    capture_output=True,
                ).returncode,
            )
        for relative in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            self.assertFalse((self.plugin / relative).exists())

    def test_positional_source_is_rejected_without_writes(self):
        before = {
            str(p.relative_to(self.market)): p.read_bytes()
            for p in self.market.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(self.market).parts
        }
        with self.assertRaises(TypeError):
            flow.create_plugin(
                self.plugin,
                self.market,
                self.root / "missing-skill",
                name="new-plugin",
                display_name="Fictional Plugin",
                description="Confirmed description",
                author="Fictional Publisher",
                languages=["en"],
                license="deferred",
            )
        self.assertEqual([], [p for p in self.plugin.iterdir() if p.name != ".git"])
        after = {
            str(p.relative_to(self.market)): p.read_bytes()
            for p in self.market.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(self.market).parts
        }
        self.assertEqual(before, after)

    def test_skeleton_without_domain_source_has_scope_rules_and_local_association(self):
        result = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Fictional Publisher",
            languages=["en"],
            license="deferred",
        )
        self.assertEqual("skeleton", result["implementation_status"])
        self.assertFalse(result["published"])
        for relative in ("SCOPE.md", "AGENTS.md", "CLAUDE.md", "docs/architecture.md"):
            self.assertTrue((self.plugin / relative).is_file(), relative)
        self.assertNotIn(
            "Current formats only", (self.plugin / "SCOPE.md").read_text()
        )  # the rule stands in the standard
        self.assertIn("Status: draft", (self.plugin / "SCOPE.md").read_text())
        skill = (self.plugin / "skills/new-plugin/SKILL.md").read_text()
        self.assertIn("<!-- plugin-skeleton: unimplemented -->", skill)
        self.assertNotIn("Fictional acceptance capability", skill)
        report = verify.verify(self.plugin)
        self.assertTrue(report["structure_valid"])
        self.assertEqual("skeleton", report["implementation_status"])
        self.assertTrue(report["local_development"]["complete"])
        self.assertFalse((self.plugin / "LICENSE").exists())
        self.assertNotEqual(
            0,
            subprocess.run(
                ["git", "-C", str(self.plugin), "rev-parse", "--verify", "HEAD"],
                capture_output=True,
            ).returncode,
        )

    def test_skeleton_cli_and_conflicting_development_rules(self):
        original = "User-owned instructions must be preserved\n"
        (self.plugin / "CUSTOM.AGENTS.md").write_text(original)
        before = (self.market / "marketplace.json").read_bytes()
        args = [
            sys.executable,
            "-B",
            str(SCRIPTS / "workflows.py"),
            "create",
            "--kind",
            "plugin",
            "--license",
            "deferred",
            "--root",
            str(self.plugin),
            "--marketplace",
            str(self.market),
            "--skeleton",
            "--name",
            "new-plugin",
            "--display-name",
            "Fictional Plugin",
            "--author",
            "Fixture",
            "--languages",
            "en",
        ]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertEqual(original, (self.plugin / "CUSTOM.AGENTS.md").read_text())
        self.assertEqual(before, (self.market / "marketplace.json").read_bytes())
        self.assertFalse((self.plugin / "plugin.json").exists())
        (self.plugin / "CUSTOM.AGENTS.md").unlink()  # owned temporary fixture only
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("skeleton", json.loads(result.stdout)["implementation_status"])

    def test_source_argument_is_unsupported_before_writes(self):
        with self.assertRaises(TypeError):
            flow.create_plugin(
                self.plugin, self.market, source=self.source, skeleton=True, license="deferred"
            )
        self.assertFalse((self.plugin / "plugin.json").exists())

    def test_import_cli_flags_are_rejected_without_changes(self):
        def snapshot():
            return {
                str(p): p.read_bytes()
                for root in (self.plugin, self.market, self.source)
                for p in root.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(root).parts
            }

        before = snapshot()
        for option in ("--source", "--import"):
            for mode in ([], ["--skeleton"]):
                with self.subTest(option=option, mode=mode):
                    result = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            str(SCRIPTS / "workflows.py"),
                            "create",
                            "--kind",
                            "plugin",
                            "--root",
                            str(self.plugin),
                            "--marketplace",
                            str(self.market),
                            "--name",
                            "new-plugin",
                            "--display-name",
                            "Fixture",
                            "--author",
                            "Fixture",
                            "--license",
                            "deferred",
                            "--languages",
                            "en",
                            option,
                            str(self.source),
                            *mode,
                        ],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(1, result.returncode)
                    self.assertIn(
                        "the call is incomplete or contains an unknown option", result.stderr
                    )
                    self.assertEqual(before, snapshot())

    def test_no_mode_does_not_silently_choose_creation(self):
        with self.assertRaisesRegex(ValueError, "only --skeleton"):
            flow.create_plugin(
                self.plugin,
                self.market,
                name="new-plugin",
                display_name="Fixture",
                author="Fixture",
                license="deferred",
            )
        self.assertFalse((self.plugin / "plugin.json").exists())

    def test_skeleton_documentation_all_language_policies(self):
        from documentation import language_policy, page_layout, validate

        for index, (languages, default) in enumerate(
            ((["en"], "en"), (["de"], "de"), (["de", "en"], "de"), (["de", "en"], "en"))
        ):
            with self.subTest(languages=languages, default=default):
                root = self.repo("skeleton-" + str(index))
                result = flow.create_plugin(
                    root,
                    self.market,
                    skeleton=True,
                    name=root.name,
                    display_name="Fictional Skeleton",
                    author="Fixture",
                    languages=languages,
                    default_language=default,
                    license="deferred",
                )
                self.assertEqual([], validate(root, texts=flow.ctx.texts))
                self.assertEqual("passed", result["checks"]["status"])
                self.assertEqual("pending", result["checks"]["functional_acceptance"])
                self.assertEqual("not_run", result["checks"]["tests"])
                self.assertEqual("not_run", result["checks"]["host_acceptance"])
                self.assertEqual("deferred", result["checks"]["licensing"]["status"])
                self.assertTrue(
                    (root / "README.md").read_text().startswith("# Fictional Skeleton\n")
                )
                for path, (_, _, language) in page_layout(language_policy(root)).items():
                    text = (root / path).read_text()
                    self.assertNotIn("{{", text)
                readme = (root / "README.md").read_text()
                self.assertIn(
                    "Nicht funktionsfähiges" if default == "de" else "Nonfunctional", readme
                )
                self.assertFalse(
                    (root / ("README.en.md" if default == "en" else "README.de.md")).exists()
                )

    def test_preserved_invalid_docs_are_reported_without_overwrite(self):
        original = "# User-owned draft\n\n{{UNRESOLVED}}\n"
        (self.plugin / "README.md").write_text(original)
        result = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Fixture",
            languages=["en"],
            license="deferred",
        )
        self.assertEqual(original, (self.plugin / "README.md").read_text())
        self.assertTrue(
            result["checks"]["plugin"]["structure_valid"]
        )  # the documentation is its own check (R51)
        self.assertEqual("needs_attention", result["checks"]["status"])
        self.assertFalse(result["checks"]["documentation"]["valid"])
        self.assertIn("Resolve", result["next"])

    def test_a_creation_that_needs_attention_carries_the_finished_message_with_its_code(
        self,
    ):  # R14
        (self.plugin / "README.md").write_text("# User-owned draft\n\n{{UNRESOLVED}}\n")
        result = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Fixture",
            languages=["en"],
            license="deferred",
        )
        self.assertEqual(
            "The setup action could not be completed, because the new plugin in "
            + str(self.plugin)
            + " did not pass all checks after it was created: documentation. "
            "The files of the new plugin were created.\n\n"
            "Please resolve what the creation reported for these areas and remove the file "
            + str(self.plugin / "plugin.json")
            + ", because a plugin whose checks did not pass is not recorded as configured. "
            "Then call /plugin-manager:setup (in Codex: $plugin-manager:setup) again.",
            result["attention_message"],
        )

    def test_a_passed_creation_carries_no_attention_message(self):  # R14
        result = flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Fixture",
            languages=["en"],
            license="deferred",
        )
        self.assertEqual("passed", result["checks"]["status"])
        self.assertNotIn("attention_message", result)

    def test_the_findings_of_the_creation_checks_come_in_the_language_of_the_person(self):  # R26
        self.create()
        empty = self.repo("not-a-marketplace")
        for language, marker in (
            ("en", "could not be completed"),
            ("de", "konnte nicht abgeschlossen werden"),
        ):
            checks = flow.creation_checks(self.plugin, empty, message_language=language)
            found = " ".join(checks["marketplace"]["errors"])
            self.assertIn(marker, found)
            self.assertNotIn("Traceback", found)
        self.assertNotIn(
            "konnte nicht",
            " ".join(
                flow.creation_checks(self.plugin, empty, message_language="en")["marketplace"][
                    "errors"
                ]
            ),
        )

    def test_final_checks_detect_host_manifest_drift_without_execution(self):
        flow.create_plugin(
            self.plugin,
            self.market,
            skeleton=True,
            name="new-plugin",
            display_name="Fictional Plugin",
            author="Fixture",
            languages=["en"],
            license="deferred",
        )
        manifest = self.plugin / ".claude-plugin/plugin.json"
        manifest.write_text("{}")
        report = flow.creation_checks(self.plugin, self.market)
        self.assertEqual("needs_attention", report["status"])
        self.assertFalse(report["plugin"]["structure_valid"])
        self.assertTrue(report["documentation"]["valid"])
        self.assertEqual("not_run", report["tests"])

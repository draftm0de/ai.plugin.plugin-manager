"""R26: the scripts delivered to plugin and marketplace repositories end a failure as its finished message (code, both languages),
never as raw error text, a traceback or an argparse usage. Fictional repositories in temporary folders; the real scripts run unchanged."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / "skills/_shared/templates"


def copy_kind(kind, target):
    """What a repository of this kind holds of the delivered files: its scripts and the shared texts of its failures."""
    shutil.copytree(
        TEMPLATES / kind / "sync/scripts",
        target / "scripts",
        ignore=shutil.ignore_patterns("__pycache__", "run_tests.py"),
    )
    shutil.copytree(
        TEMPLATES / kind / "sync/skills/_shared",
        target / "skills/_shared",
        ignore=shutil.ignore_patterns("__pycache__", "references"),
    )


def run(root, script, *args):
    return subprocess.run(
        [sys.executable, "-B", "scripts/" + script, *args], cwd=root, capture_output=True, text=True
    )


class DeliveredFailureMessageTests(unittest.TestCase):
    def folder(self, kind):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        copy_kind(kind, root)
        return root

    def assert_finished(self, result, first_sentence, second_start):
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        self.assertEqual(
            (first_sentence, True),
            (
                result.stderr.split("\n\n")[0],
                result.stderr.split("\n\n")[1].startswith(second_start),
            ),
            result.stderr,
        )
        for raw in ("Traceback", "ERROR:", "usage:", "ValueError"):
            self.assertNotIn(raw, result.stderr)

    def test_a_plugin_that_pins_a_version_is_stopped_with_its_message_in_both_languages(
        self,
    ):  # plugin.py
        root = self.folder("plugin")
        (root / "skills/example").mkdir(parents=True)
        (root / "skills/example/SKILL.md").write_text(
            "---\nname: example\ndescription: Fictional.\n---\n# Example\n"
        )
        (root / "plugin.json").write_text(
            json.dumps({"name": "fictional", "description": "Fictional", "version": "1.0.0"})
        )
        path = root / "plugin.json"
        self.assert_finished(
            run(root, "plugin.py", "check"),
            "The check action could not be completed, because %s pins a version, but a plugin repository is distributed by its commits. Nothing was changed."
            % path,
            "Please remove the version from that file. Then run the command again.",
        )
        self.assert_finished(
            run(root, "plugin.py", "sync", "--message-language", "de"),
            "Die Aktion sync konnte nicht abgeschlossen werden, weil %s eine Version festlegt, ein Plugin-Repository aber über seine Commits verteilt wird. Es wurde nichts geändert."
            % path,
            "Bitte entferne die Version aus dieser Datei. Führe danach den Befehl erneut aus.",
        )

    def test_stale_host_files_name_the_files_and_an_invalid_call_is_the_finished_message_with_exit_1(
        self,
    ):  # plugin.py
        root = self.folder("plugin")
        (root / "skills/example").mkdir(parents=True)
        (root / "skills/example/SKILL.md").write_text(
            "---\nname: example\ndescription: Fictional.\n---\n# Example\n"
        )
        (root / "plugin.json").write_text(
            json.dumps({"name": "fictional", "description": "Fictional"})
        )
        self.assert_finished(
            run(root, "plugin.py", "check"),
            "The check action could not be completed, because the committed host files are missing or out of date (.claude-plugin/plugin.json). Nothing was changed.",
            "Please generate them again by running this command in a terminal in the repository folder:",
        )
        self.assertFalse((root / ".claude-plugin").exists())  # a check writes nothing
        self.assertEqual(0, run(root, "plugin.py", "sync").returncode)
        self.assertEqual(0, run(root, "plugin.py", "check").returncode)
        self.assert_finished(
            run(root, "plugin.py", "build"),
            "The sync action could not be completed, because the call is incomplete or contains an unknown option. Nothing was changed.",
            "Please repeat the call as the skill describes it.",
        )

    def test_a_marketplace_entry_that_embeds_a_plugin_and_stale_catalogs_are_stopped_with_their_messages(
        self,
    ):  # marketplace.py
        root = self.folder("marketplace")
        entry = {
            "name": "fictional-plugin",
            "displayName": "Fictional",
            "description": "Fictional plugin",
            "repository": "https://github.com/example/fictional-plugin.git",
        }
        config = {
            "name": "fictional-market",
            "displayName": "Fictional Market",
            "owner": {"name": "Fixture"},
            "plugins": [dict(entry, path="./plugins/x")],
        }
        (root / "marketplace.json").write_text(json.dumps(config))
        self.assert_finished(
            run(root, "marketplace.py", "sync"),
            "The sync action could not be completed, because an entry in %s embeds a plugin folder, but a marketplace embeds no plugin. Nothing was changed."
            % (root / "marketplace.json"),
            "Please name the separate GitHub repository of that plugin instead.",
        )
        config["plugins"] = [entry]
        (root / "marketplace.json").write_text(json.dumps(config))
        self.assert_finished(
            run(root, "marketplace.py", "check"),
            "The check action could not be completed, because the catalogs of the marketplace are missing or out of date (.claude-plugin/marketplace.json, .agents/plugins/marketplace.json). Nothing was changed.",
            "Please generate them again by running this command in a terminal in the repository folder:",
        )
        config["plugins"] = [{"name": "fictional-plugin", "repository": entry["repository"]}]
        (root / "marketplace.json").write_text(json.dumps(config))
        self.assert_finished(
            run(root, "marketplace.py", "check", "--message-language", "de"),
            "Die Aktion check konnte nicht abgeschlossen werden, weil die Datei %s einen Inhalt hat, den diese Version nicht liest. Es wurde nichts geändert."
            % (root / "marketplace.json"),
            "Bitte bringe die Datei auf das aktuelle Format (sie wird nie automatisch umgewandelt).",
        )

    def test_a_catalog_field_of_the_wrong_type_is_stopped_with_its_message_not_as_an_unknown_cause(
        self,
    ):  # marketplace.py
        root = self.folder("marketplace")
        path = root / "marketplace.json"
        entry = {
            "name": "fictional-plugin",
            "displayName": "Fictional",
            "description": "Fictional",
            "repository": "https://github.com/example/fictional-plugin.git",
        }
        base = {
            "name": "fictional-market",
            "displayName": "Fictional Market",
            "owner": {"name": "Fixture"},
            "plugins": [entry],
        }
        for config in (
            {**base, "plugins": "fictional-plugin"},
            {**base, "name": 7},
            {**base, "plugins": [dict(entry, name=["x"])]},
            {**base, "plugins": [dict(entry, description=3)]},
            {**base, "plugins": ["fictional-plugin"]},
            ["not", "an", "object"],
        ):
            path.write_text(json.dumps(config))
            self.assert_finished(
                run(root, "marketplace.py", "check"),
                "The check action could not be completed, because the file %s has a content this version does not read. Nothing was changed."
                % path,
                "Please bring the file to the current format (it is never converted automatically). Then run the command again.",
            )
        path.write_text(json.dumps({**base, "plugins": [dict(entry, repository=5)]}))
        self.assertIn("no GitHub clone address", run(root, "marketplace.py", "check").stderr)

    def test_a_missing_local_checkout_is_stopped_with_its_message(self):  # local_plugins.py
        root = self.folder("marketplace")
        entry = {
            "name": "fictional-plugin",
            "displayName": "Fictional",
            "description": "Fictional plugin",
            "repository": "https://github.com/example/fictional-plugin.git",
        }
        (root / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "fictional-market",
                    "displayName": "Fictional Market",
                    "owner": {"name": "Fixture"},
                    "plugins": [entry],
                }
            )
        )
        self.assert_finished(
            run(root, "local_plugins.py", "install-local", "--dry-run"),
            "The install-local action could not be completed, because no local folder is recorded for the plugin fictional-plugin in %s. Nothing was changed."
            % (root / ".local/marketplace.json"),
            "Please either run /plugin-manager:setup (in Codex: $plugin-manager:setup) in this marketplace to record it or enter the folder in that file yourself.",
        )
        self.assert_finished(
            run(root, "local_plugins.py", "install-local", "--target", "other"),
            "The install-local action could not be completed, because the call is incomplete or contains an unknown option. Nothing was changed.",
            "Please repeat the call as the skill describes it.",
        )

    def test_a_failing_host_command_says_that_the_copies_were_replaced(self):  # local_plugins.py
        root = self.folder("marketplace")
        plugin = root / "checkout"
        (plugin / "skills/example").mkdir(parents=True)
        (plugin / "skills/example/SKILL.md").write_text(
            "---\nname: example\ndescription: Fictional.\n---\n# Example\n"
        )
        repository = "https://github.com/example/fictional-plugin"
        (plugin / "plugin.json").write_text(
            json.dumps(
                {
                    "name": "fictional-plugin",
                    "description": "Fictional",
                    "repository": repository,
                    "extensions": {
                        "io.draftmode.distribution": {"skillRoot": "skills", "catalogs": False}
                    },
                }
            )
        )
        entry = {
            "name": "fictional-plugin",
            "displayName": "Fictional",
            "description": "Fictional plugin",
            "repository": repository + ".git",
        }
        (root / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "fictional-market",
                    "displayName": "Fictional Market",
                    "owner": {"name": "Fixture"},
                    "plugins": [entry],
                }
            )
        )
        (root / ".local").mkdir()
        (root / ".local/marketplace.json").write_text(
            json.dumps({"sources": {"fictional-plugin": str(plugin)}})
        )
        host = root / "bin/claude"  # a fictional host command that always fails
        host.parent.mkdir()
        host.write_text("#!/bin/sh\nexit 7\n")
        host.chmod(0o755)
        with patch.dict(os.environ, {"PATH": str(host.parent) + os.pathsep + os.environ["PATH"]}):
            result = run(root, "local_plugins.py", "install-local")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertTrue(
            result.stderr.split("\n\n")[0].endswith(
                "ended with an error. The development copies below dist/local-development were replaced, and whether the failed command "
                "changed anything at the host is not known."
            ),
            result.stderr,
        )
        self.assertTrue((root / "dist/local-development/claude-marketplace").is_dir())

    def assert_finding(self, result, message):
        """A check of a wrong or unclear repository stays a result (exit 1) whose finding is the finished message."""
        self.assertEqual((1, ""), (result.returncode, result.stderr))
        report = json.loads(result.stdout)
        self.assertFalse(report["valid"])
        self.assertEqual([message], report["errors"])

    def test_a_repository_kind_that_is_missing_unclear_or_wrong_is_a_finding_with_its_finished_message_in_every_check(
        self,
    ):  # verify/structure.py, verify/standards.py
        for kind in ("plugin", "marketplace"):
            root = self.folder(kind)
            both, none, missing = root / "both", root / "none", root / "missing"
            both.mkdir()
            (both / "plugin.json").write_text("{}")
            (both / "marketplace.json").write_text("{}")
            none.mkdir()
            for script in ("verify/structure.py", "verify/standards.py"):
                with self.subTest(kind=kind, script=script):
                    self.assert_finding(
                        run(root, script, "--source", str(missing)),
                        "The verify action could not be completed, because the repository folder %s does not exist. Nothing was changed.\n\n"
                        "Please name the folder of an existing plugin or marketplace repository."
                        % missing,
                    )
                    for folder in (both, none):
                        self.assert_finding(
                            run(root, script, "--source", str(folder)),
                            "The verify action could not be completed, because the folder %s holds either both or neither of a plugin file and a marketplace file, so it is not clear which kind of repository it is. Nothing was changed.\n\n"
                            "Please name the exact folder of one plugin repository or one marketplace repository and say which kind it is."
                            % folder,
                        )
                    self.assert_finding(
                        run(root, script, "--source", str(none), "--kind", "plugin"),
                        "The verify action could not be completed, because the folder %s holds no plugin file, but a plugin repository was requested. Nothing was changed.\n\n"
                        "Please either name the folder of a plugin repository or ask for the marketplace kind."
                        % none,
                    )
                    self.assert_finding(
                        run(
                            root,
                            script,
                            "--source",
                            str(none),
                            "--kind",
                            "marketplace",
                            "--message-language",
                            "de",
                        ),
                        "Die Aktion verify konnte nicht abgeschlossen werden, weil der Ordner %s keine Marketplace-Datei enthält, obwohl ein Marketplace-Repository verlangt wurde. Es wurde nichts geändert.\n\n"
                        "Bitte gib entweder den Ordner eines Marketplace-Repositorys an oder verlange ein Plugin-Repository."
                        % none,
                    )

    def test_a_check_with_several_problems_lists_each_as_its_finished_message_in_the_language_of_the_call(
        self,
    ):  # verify/structure.py, standards.py, conventions.py, hashes.py
        root = self.folder("plugin")
        (root / "plugin.json").write_text(
            json.dumps({"name": "Bad Name", "description": "Fictional"})
        )
        self.assert_finding(
            run(root, "verify/structure.py", "--source", str(root)),
            "The verify action could not be completed, because the plugin name in %s is not written in lowercase words joined by single hyphens. Nothing was changed.\n\n"
            "Please change it, for example to my-plugin. Then run the command again."
            % (root / "plugin.json"),
        )
        self.assert_finding(
            run(root, "verify/structure.py", "--source", str(root), "--message-language", "de"),
            "Die Aktion verify konnte nicht abgeschlossen werden, weil der Plugin-Name in %s nicht aus kleingeschriebenen, mit einzelnen Bindestrichen verbundenen Wörtern besteht. Es wurde nichts geändert.\n\n"
            "Bitte ändere ihn, zum Beispiel in mein-plugin. Führe danach den Befehl erneut aus."
            % (root / "plugin.json"),
        )
        result = run(
            root, "verify/standards.py", "--source", str(root)
        )  # no managed file is in this repository: every one is a finding of its own
        report = json.loads(result.stdout)
        self.assertEqual((1, False, 6), (result.returncode, report["valid"], len(report["errors"])))
        self.assertTrue(
            report["errors"][0].startswith(
                "The verify action could not be completed, because the managed file %s is missing or is a link. Nothing was changed.\n\nPlease bring the managed files back"
                % (root / "docs/standards/coding.md")
            )
        )
        (root / "tests/regression").mkdir(parents=True)
        self.assert_finding(
            run(root, "verify/conventions.py", "--source", str(root)),
            "The verify action could not be completed, because the folder %s is not a test folder of the standard. Nothing was changed.\n\n"
            "Please move the tests into one of the folders unit, integration, contracts, behavior, native, fixtures or support."
            % (root / "tests/regression"),
        )
        result = run(
            root, "verify/hashes.py", "--source", str(root)
        )  # a plugin without synchronized files has nothing to check
        self.assertEqual(
            (0, True, 0),
            (
                result.returncode,
                json.loads(result.stdout)["valid"],
                json.loads(result.stdout)["sync_structures"],
            ),
        )


if __name__ == "__main__":
    unittest.main()

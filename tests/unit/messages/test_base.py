"""R30: the module messages builds the layout once."""

import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / "skills/_shared"
MESSAGES = ROOT / "skills/_plugins/plugin-manager/messages"


def load(name):
    spec = importlib.util.spec_from_file_location(
        "managed_" + name, MESSAGES / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MessagesBaseTests(unittest.TestCase):
    def setUp(self):
        self.base = load("base")

    def own(self, entry, commands=None):
        """A folder skills with the texts of the module plus one fictional own failure OWN."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        skills = Path(directory.name)
        shutil.copytree(
            MESSAGES / "texts", skills / "_plugins/plugin-manager/messages/texts"
        )
        folder = skills / "_shared/messages/plugin"
        folder.mkdir(parents=True)
        for language in ("de", "en"):
            data = {
                "failures": {
                    "OWN": {key: value[language] for key, value in entry.items()}
                }
            }
            (folder / (language + ".json")).write_text(
                json.dumps(data), encoding="utf-8"
            )
        if commands:
            (folder / "neutral.json").write_text(
                json.dumps({"commands": {"OWN": commands}})
            )
        return skills

    def test_a_code_without_a_wording_is_reported_as_not_known_and_own_texts_use_the_same_layout(
        self,
    ):
        text = self.base.render_failure(
            self.base.Texts.of(SHARED.parent), "NO_SUCH_CODE", "de", "demo", "count"
        )
        self.assertIn("weil die Ursache nicht bekannt ist", text)
        own = self.base.Texts.of(
            self.own(
                {
                    "cause": {"en": "x {path}", "de": "y {path}"},
                    "fix": {"en": "Please z", "de": "Bitte w"},
                }
            )
        )
        self.assertIn(
            "because x /a.",
            self.base.render_failure(own, "OWN", "en", "demo", "count", path="/a"),
        )
        self.assertEqual("en", self.base.pick_language("fr"))
        self.assertEqual("de", self.base.pick_language("de-AT"))

    def test_a_fix_made_of_commands_stands_in_one_code_block_between_request_and_repeat(
        self,
    ):
        own = self.base.Texts.of(
            self.own(
                {
                    "cause": {"en": "x", "de": "y"},
                    "fix": {"en": "Please run", "de": "Bitte f\u00fchre aus"},
                    "after": {"en": "It is local.", "de": "Das bleibt lokal."},
                },
                ["git init", "cd {path}"],
            )
        )
        parts = self.base.render_failure(
            own, "OWN", "en", "demo", "count", path="/a"
        ).split("\n\n")
        self.assertEqual(
            [
                "Please run:",
                "```bash\ngit init\ncd /a\n```",
                "It is local. Then call /demo:count (in Codex: $demo:count) again.",
            ],
            parts[1:],
        )

    def shipped_commands(self, shared):
        """Gives two shipped codes fictional commands."""
        (shared / "_plugins/plugin-manager/messages/texts/neutral.json").write_text(
            json.dumps(
                {"commands": {"UNKNOWN": ["make check"], "ARGS_INVALID": ["make help"]}}
            )
        )

    def test_an_own_neutral_entry_of_the_same_code_replaces_the_shipped_commands_and_others_stay(
        self,
    ):  # R30
        shared = self.own(
            {
                "cause": {"en": "x", "de": "y"},
                "fix": {"en": "Please run", "de": "Bitte f\u00fchre aus"},
            }
        )
        self.shipped_commands(shared)
        (shared / "_shared/messages/plugin/neutral.json").write_text(
            json.dumps(
                {"commands": {"OWN": ["git init"], "ARGS_INVALID": ["make usage"]}}
            )
        )
        texts = self.base.Texts.of(shared)
        self.assertEqual(
            {
                "UNKNOWN": ["make check"],
                "ARGS_INVALID": ["make usage"],
                "OWN": ["git init"],
            },
            texts.neutral("commands"),
        )
        self.assertIn(
            "```bash\nmake usage\n```",
            self.base.render_failure(texts, "ARGS_INVALID", "en", "demo", "count"),
        )
        self.assertIn(
            "```bash\nmake check\n```",
            self.base.render_failure(texts, "UNKNOWN", "en", "demo", "count"),
        )

    def test_the_shipped_neutral_commands_work_without_own_texts(self):  # R30
        shared = self.own(
            {"cause": {"en": "x", "de": "y"}, "fix": {"en": "a", "de": "b"}}
        )
        self.shipped_commands(shared)
        shutil.rmtree(shared / "_shared")
        texts = self.base.Texts.of(shared)
        self.assertEqual(
            {"UNKNOWN": ["make check"], "ARGS_INVALID": ["make help"]},
            texts.neutral("commands"),
        )
        self.assertIn(
            "because the cause is not known",
            self.base.render_failure(texts, "UNKNOWN", "en", "demo", "count"),
        )

    def test_the_texts_of_another_module_add_failures_and_missing_ones_are_damaged(
        self,
    ):
        skills = self.own(
            {"cause": {"en": "x", "de": "y"}, "fix": {"en": "a", "de": "b"}}
        )
        module = skills / "module"
        module.mkdir()
        (module / "en.json").write_text(
            json.dumps({"failures": {"OF_MODULE": {"cause": "m", "fix": "Please n"}}})
        )
        texts = self.base.Texts.of(skills, module)
        self.assertIn(
            "because m.",
            self.base.render_failure(texts, "OF_MODULE", "en", "demo", "count"),
        )
        self.assertIn("OWN", texts.failures("en"))
        self.assertIn(
            "cannot be read",
            self.base.render_failure(texts, "OF_MODULE", "de", "demo", "count"),
        )

    def test_missing_or_damaged_texts_give_the_emergency_message_never_an_error(self):
        entry = {
            "cause": {"en": "x", "de": "y"},
            "fix": {"en": "Please z", "de": "Bitte w"},
        }
        damaged = [self.own(entry) for _ in range(4)]
        (damaged[0] / "_plugins/plugin-manager/messages/texts/de.json").unlink()
        (damaged[1] / "_shared/messages/plugin/de.json").write_text("not json")
        (damaged[2] / "_shared/messages/plugin/de.json").write_text(
            json.dumps({"layout": {}})
        )  # the layout is managed
        (damaged[3] / "_shared/messages/plugin/de.json").write_text(
            json.dumps({"failures": {"OWN": {"cause": "y"}}})
        )
        for folder in damaged:
            text = self.base.render_failure(
                self.base.Texts.of(folder), "OWN", "de", "demo", "count"
            )
            first, second = text.split("\n\n")
            self.assertIn(
                "because the message texts of the plugin cannot be read", first
            )
            self.assertTrue(
                second.endswith("Then call /demo:count (in Codex: $demo:count) again."),
                text,
            )

    def test_a_failure_no_script_reported_has_a_finished_text_that_claims_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            0,
            self.base.main(
                ["--skill", "count", "--message-language", "de"],
                out,
                err,
                self.base.Texts.of(SHARED.parent),
                "demo",
            ),
        )
        self.assertIn(
            "Die Aktion count konnte nicht abgeschlossen werden, weil die Ursache nicht bekannt ist",
            out.getvalue(),
        )
        self.assertIn("Ob etwas geändert wurde, ist nicht bekannt.", out.getvalue())
        self.assertNotIn("Es wurde nichts geändert", out.getvalue())
        self.assertEqual(
            1,
            self.base.main(
                ["--message-language", "en"],
                io.StringIO(),
                err,
                self.base.Texts.of(SHARED.parent),
                "demo",
            ),
        )
        self.assertIn("incomplete or contains an unknown option", err.getvalue())

    def test_a_stop_says_was_stopped_and_a_named_change_replaces_nothing_was_changed(
        self,
    ):
        text = self.base.render_failure(
            self.base.Texts.of(SHARED.parent),
            "UNKNOWN",
            "en",
            "demo",
            "count",
            changed="The language you chose was saved.",
            stopped=True,
        )
        self.assertTrue(
            text.startswith(
                "The count action was stopped, because the cause is not known (an unexpected error). The language you chose was saved."
            )
        )

    def test_the_plugin_name_comes_from_plugin_json_never_from_a_constant(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills/x/scripts").mkdir(parents=True)
            self.assertIsNone(
                self.base.plugin_name_from(root / "skills/x/scripts/a.py")
            )
            (root / "plugin.json").write_text(json.dumps({"name": "word-counter"}))
            self.assertEqual(
                "word-counter",
                self.base.plugin_name_from(root / "skills/x/scripts/a.py"),
            )
            (root / "plugin.json").write_text(json.dumps({"name": "renamed"}))
            self.assertEqual(
                "renamed", self.base.plugin_name_from(root / "skills/x/scripts/a.py")
            )

    def test_the_plugin_name_is_found_in_a_package_with_only_the_codex_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills/x/scripts").mkdir(parents=True)
            (root / ".codex-plugin").mkdir()
            (root / ".codex-plugin/plugin.json").write_text(
                json.dumps({"name": "paper-boat"})
            )
            self.assertEqual(
                "paper-boat", self.base.plugin_name_from(root / "skills/x/scripts/a.py")
            )
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin/plugin.json").write_text(
                json.dumps({"name": "claude-first"})
            )
            self.assertEqual(
                "claude-first",
                self.base.plugin_name_from(root / "skills/x/scripts/a.py"),
            )

    def test_the_frame_falls_back_to_the_saved_language_and_takes_what_was_changed_as_a_fact(
        self,
    ):
        base, texts = (
            self.base,
            self.base.Texts.of(
                self.own(
                    {
                        "cause": {"en": "x", "de": "y"},
                        "fix": {"en": "Please z", "de": "Bitte w"},
                    }
                )
            ),
        )
        for language, sentence in (
            ("en", "The language was saved."),
            ("de", "Die Sprache wurde gespeichert."),
        ):
            data = json.loads((texts.own / (language + ".json")).read_text())
            data["changed"] = {"language": sentence}
            (texts.own / (language + ".json")).write_text(
                json.dumps(data), encoding="utf-8"
            )

        def configure(parser):
            parser.add_argument("--changed")

        def raising(code, **facts):
            def body(args, language, out):
                raise base.Failure(code, **facts)

            return body

        def call(argv, body, saved):
            err = io.StringIO()
            self.assertEqual(
                1,
                base.run(
                    "count",
                    argv,
                    "demo",
                    io.StringIO(),
                    err,
                    configure,
                    body,
                    texts,
                    saved_language=saved,
                ),
            )
            return err.getvalue()

        self.assertIn("weil y.", call([], raising("OWN"), lambda args: "de"))
        self.assertIn("because x.", call([], raising("OWN"), lambda args: None))
        self.assertIn(
            "because x.",
            call(["--message-language", "en"], raising("OWN"), lambda args: "de"),
        )
        self.assertIn(
            "because x. The language was saved.",
            call(["--changed", "language"], raising("OWN"), None),
        )
        self.assertIn(
            "because x. Die Sprache wurde gespeichert.".replace(
                "because x", "weil y"
            ).replace(" Die", " Die"),
            call(
                ["--message-language", "de"], raising("OWN", changed="language"), None
            ),
        )
        self.assertIn(
            "Whether anything was changed is not known.",
            call([], raising("UNKNOWN"), None),
        )
        self.assertIn(
            "Nothing was changed.", call([], raising("UNKNOWN", changed="none"), None)
        )
        self.assertIn("was stopped", call([], raising("OWN", stopped=True), None))

    def test_the_command_frame_prints_finished_messages_and_never_raw_errors(self):
        import io

        base = self.base

        def configure(parser):
            parser.add_argument("--name", required=True)

        def body(args, language, out):
            if args.name == "bad":
                raise base.Failure("LANGUAGE_TAG_INVALID")
            if args.name == "boom":
                raise RuntimeError("raw internal text 17")
            out.write("ok " + args.name + " " + language + "\\n")

        for argv, status, in_out, in_err in (
            (["--name", "a", "--message-language", "de"], 0, "ok a de", ""),
            (
                ["--name", "bad", "--message-language", "de"],
                1,
                "",
                "weil das Sprachkürzel nicht gültig ist",
            ),
            (["--name", "boom"], 1, "", "because the cause is not known"),
            (["--message-language", "de"], 1, "", "weil der Aufruf unvollständig ist"),
            (["--unknown"], 1, "", "because the call is incomplete"),
        ):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(
                status,
                base.run(
                    "count",
                    argv,
                    "demo",
                    out,
                    err,
                    configure,
                    body,
                    base.Texts.of(SHARED.parent),
                ),
                argv,
            )
            self.assertIn(in_out, out.getvalue())
            self.assertIn(in_err, err.getvalue())
            self.assertNotIn("raw internal text", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main()

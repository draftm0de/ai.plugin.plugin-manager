import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from verify.docs import outline

from tests.support.bound import Bound
from tests.support.delivery import CTX

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())
SPEC = importlib.util.spec_from_file_location(
    "documentation", ROOT / "skills/_shared/scripts/documentation.py"
)
doc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(doc)

doc = Bound(doc, CTX)


class JournalUndoTests(unittest.TestCase):
    def test_a_failure_after_creating_nested_folders_leaves_nothing_behind(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            journal = doc.Journal()
            journal.write(base / "a/page.md", b"fictional")
            journal.write(base / "a/b/c/page.md", b"fictional")
            journal.undo()
            self.assertEqual([], list(base.iterdir()))


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "SKILL.md").write_text(
            "---\nname: fictional-demo\n---\n# Demo\nA fictional test skill.\n"
        )
        self.output = self.root / "output"

    def give_icon(self, output=None):
        """The plugin's one icon: the documentation only references it and never copies it."""
        icon = Path(output or self.output) / "assets/icon.png"
        icon.parent.mkdir(parents=True, exist_ok=True)
        icon.write_bytes(b"fictional icon")

    def fill(self):
        for name in outline():
            path = self.output / name
            text = path.read_text()
            text = re.sub(r"\{\{[^}]+\}\}", "Verified fictional example.", text)
            path.write_text(text)

    def test_scaffold_never_writes_an_unsupported_internal_source_pointer(self):
        for relative in ("legacy-skill", ".claude/skills/example"):
            with tempfile.TemporaryDirectory() as directory:
                repo = Path(directory)
                source = repo / relative
                source.mkdir(parents=True)
                (source / "SKILL.md").write_text("---\nname: example\n---\n")
                before = {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
                with self.assertRaisesRegex(ValueError, "Unsupported source layout"):
                    doc.scaffold(source, repo, languages=["en"])
                self.assertEqual(
                    before, {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
                )

    def test_every_page_of_the_former_structure_of_a_plugin_is_a_warning_and_is_never_converted(
        self,
    ):  # R37
        (self.output / "docs/en").mkdir(parents=True)
        (self.output / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        formers = ("README.md", "usage.md", "screens.md", "faq.md", "storage.md", "plugins.md")
        for former in formers:
            (self.output / "docs/en" / former).write_text("# old")
        found = doc.validate(self.output, "en")
        for former in formers:
            with self.subTest(page=former):
                self.assertIn(
                    f"docs/en/{former}: page of the former structure; remove it (nothing is converted)",
                    found,
                )
                self.assertEqual("# old", (self.output / "docs/en" / former).read_text())
        self.assertNotIn(
            "docs/en/files.md: page of the former structure; remove it (nothing is converted)",
            found,
        )  # files.md belongs to a plugin

    def test_the_removed_source_pointer_is_rejected_with_a_reason_and_nothing_is_converted(self):
        repo = self.root / "repository"
        (repo / "docs").mkdir(parents=True)
        (repo / "skills/one").mkdir(parents=True)
        (repo / "skills/one/SKILL.md").write_text("---\nname: one\n---\n")
        manifest = repo / "docs/documentation.json"
        text = json.dumps(
            {
                "schema_version": 1,
                "source_skill": "skills/one",
                "documentation": {"languages": ["en"], "default_language": "en"},
            }
        )
        manifest.write_text(text)
        for call in (lambda: doc.scaffold(repo, self.output, languages=["en"]),):
            with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_SOURCE_SKILL"):
                call()
        self.assertFalse(self.output.exists())
        self.assertEqual(text, manifest.read_text())

    def test_standalone_frontmatter_never_bypasses_source_preflight(self):
        (self.source / ".claude/skills").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "Unsupported source layout"):
            doc.scaffold(self.source, self.output, languages=["en"])
        self.assertFalse(self.output.exists())
        (self.source / ".claude/skills").rmdir()
        (self.source / "docs").mkdir()
        (self.source / "docs/documentation.json").write_text('{"schema_version":true}')
        with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
            doc.scaffold(self.source, self.output, languages=["en"])
        self.assertFalse(self.output.exists())

    def test_noninteger_schema_rejected_before_scaffolding(self):
        (self.output / "docs").mkdir(parents=True)
        path = self.output / "docs/documentation.json"
        for version in (True, 1.0):
            path.write_text(
                json.dumps(
                    {
                        "schema_version": version,
                        "documentation": {"languages": ["en"], "default_language": "en"},
                    }
                )
            )
            before = {str(p): p.read_bytes() for p in self.output.rglob("*") if p.is_file()}
            with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
                doc.scaffold(self.source, self.output, languages=["en"])
            self.assertEqual(
                before, {str(p): p.read_bytes() for p in self.output.rglob("*") if p.is_file()}
            )

    def test_obsolete_source_layout_and_language_inference_are_rejected(self):
        repo = self.root / "repository"
        old = repo / ".claude/skills/example"
        old.mkdir(parents=True)
        (old / "SKILL.md").write_text("---\nname: example\n---\n")
        with self.assertRaisesRegex(ValueError, "Unsupported source layout"):
            doc.source_skills(repo)
        (repo / "SKILL.md").write_text("# Old pointer")
        with self.assertRaisesRegex(ValueError, "Unsupported source layout"):
            doc.source_skills(repo)
        (repo / "docs/de").mkdir(parents=True)
        (repo / "docs/en").mkdir()
        (repo / "README.en.md").write_text("Existing content")
        (repo / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "extra_sources": [],
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        before = {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
        with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
            doc.language_policy(repo)
        self.assertEqual(before, {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()})

    def test_scaffold_is_bilingual_preserves_existing_and_references_the_single_icon(self):
        result = doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.assertEqual(len(outline()), 12)
        skills = len(list(self.source.rglob("SKILL.md")))
        self.assertEqual(
            len(result["created"]), 13 + 2 * skills
        )  # documentation.json, two READMEs, ten pages and one per skill and language
        self.assertFalse((self.output / "docs/assets").exists())  # no second copy of the icon
        self.assertIn("assets/icon.png", (self.output / "README.md").read_text())
        self.assertIn("assets/icon.png is missing", " ".join(doc.validate(self.output)))
        self.give_icon()
        self.assertNotIn("assets/icon.png is missing", " ".join(doc.validate(self.output)))
        (self.output / "README.md").write_text("Existing user content")
        self.assertEqual(
            doc.scaffold(self.source, self.output, languages=["de", "en"])["created"], []
        )
        self.assertEqual((self.output / "README.md").read_text(), "Existing user content")

    def test_validation_rejects_unwritten_scaffold_then_accepts_complete_structure(self):
        doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.assertTrue(any("still to be written" in item for item in doc.validate(self.output)))
        generated = (self.output / "docs/en/skills.md").read_text()
        self.assertNotIn("{{", generated)  # a generated page never shows a raw placeholder
        self.fill()
        self.give_icon()
        self.assertEqual(doc.validate(self.output), [])

    def test_validation_detects_broken_links_missing_locale_and_heading_drift(self):
        doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.fill()
        page = self.output / "docs/en/installation.md"
        page.write_text(
            page.read_text().replace("## Update", "## Changed heading") + "\n[Broken](missing.md)\n"
        )
        (self.output / "README.en.md").unlink()
        errors = "\n".join(doc.validate(self.output))
        self.assertIn("missing page", errors)
        self.assertIn("missing link target", errors)
        self.assertIn("headings", errors)

    def test_validation_warns_about_a_machine_path_and_about_a_start_page_without_the_icon(
        self,
    ):  # R37
        doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.fill()
        self.give_icon()
        self.assertNotIn("machine-specific path", "\n".join(doc.validate(self.output)))
        self.assertNotIn("must be referenced", "\n".join(doc.validate(self.output)))
        page = self.output / "docs/en/installation.md"
        page.write_text(page.read_text() + "\nFictional path /Users/fictional/project\n")
        readme = self.output / "README.md"
        readme.write_text(readme.read_text().replace("assets/icon.png", ""))
        errors = "\n".join(doc.validate(self.output))
        self.assertIn("docs/en/installation.md: machine-specific path", errors)
        self.assertIn("README.md: the icon assets/icon.png must be referenced", errors)

    def test_a_page_of_the_person_at_a_generated_path_stops_the_whole_scaffold_and_leaves_no_new_file(
        self,
    ):  # R34, R53
        (self.output / "docs/en").mkdir(parents=True)
        (self.output / "docs/documentation.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "documentation": {"languages": ["en"], "default_language": "en"},
                }
            )
        )
        (self.output / "docs/en/development.md").write_text(
            "# Own development notes\n\nWritten by hand.\n"
        )

        def state():
            return {
                str(p): (p.read_bytes() if p.is_file() else None) for p in self.output.rglob("*")
            }  # files and folders

        before = state()
        with self.assertRaises(ValueError) as caught:
            doc.scaffold(self.source, self.output, languages=["en"])
        self.assertEqual("page_not_generated", caught.exception.code)
        self.assertEqual(before, state())
        self.assertFalse((self.output / "README.md").exists())

    def test_validation_checks_language_switch_and_anchor(self):
        doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.fill()
        page = self.output / "docs/en/installation.md"
        page.write_text(
            page.read_text().replace("[Deutsch](../de/installation.md)", "Deutsch")
            + "\n[Missing section](concepts.md#does-not-exist)\n"
        )
        errors = "\n".join(doc.validate(self.output))
        self.assertIn("counterpart", errors)
        self.assertIn("heading anchor", errors)

    def test_refuses_skill_output_symlinks(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            doc.scaffold(self.source, self.source, languages=["de", "en"])
        self.output.mkdir()
        (self.output / "docs").symlink_to(self.source, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "DOCS_OUTPUT_PATH_UNSAFE"):
            doc.scaffold(self.source, self.output, languages=["de", "en"])
        self.assertFalse((self.output / "README.md").exists())

    def test_english_and_german_templates_have_localized_headings(self):
        headings = outline()
        self.assertEqual(headings["README.md"][0], "Schnellstart")
        self.assertEqual(headings["README.en.md"][0], "Quick start")
        self.assertEqual(["📖 Skills"], headings["docs/de/skills.md"])
        self.assertEqual(["📖 Skills"], headings["docs/en/skills.md"])

    def test_a_repository_without_a_skill_is_rejected(self):
        repo = self.root / "empty"
        repo.mkdir()
        with self.assertRaisesRegex(ValueError, "No skill found"):
            doc.inspect(repo)

    def test_single_language_and_english_default_layouts(self):
        for languages, default in ((["en"], "en"), (["de"], "de"), (["en", "de"], "en")):
            with self.subTest(languages=languages):
                output = self.root / ("-".join(languages))
                doc.scaffold(self.source, output, languages=languages, default_language=default)
                policy = doc.language_policy(output)
                pages = doc.page_layout(policy)
                self.assertEqual(6 * len(languages), len(pages))
                for path in output.rglob("*.md"):  # also the page of every skill
                    path.write_text(
                        re.sub(r"\{\{[^}]+\}\}", "Fictional example.", path.read_text())
                    )
                self.give_icon(output)
                self.assertEqual([], doc.validate(output))
                self.assertIn(
                    "## ⚡ Quick start" if default == "en" else "## ⚡ Schnellstart",
                    (output / "README.md").read_text(),
                )
                if len(languages) == 1:
                    self.assertFalse((output / "README.en.md").exists())
                    self.assertFalse((output / "README.de.md").exists())
                    other = "de" if default == "en" else "en"
                    self.assertFalse((output / "docs" / other).exists())
                else:
                    self.assertTrue((output / "README.de.md").is_file())
                again = doc.scaffold(self.source, output)[
                    "created"
                ]  # only generated pages are written anew
                self.assertTrue(
                    all(name.rsplit("/", 1)[1] in doc.GENERATED_PAGES["plugin"] for name in again),
                    again,
                )

    def test_policy_rejects_invalid_or_conflicting_choices_before_writes(self):
        for languages, default in (
            ([], "en"),
            (["en", "en"], "en"),
            (["fr"], "fr"),
            (["en"], "de"),
        ):
            with self.assertRaises(ValueError):
                doc.scaffold(
                    self.source, self.output, languages=languages, default_language=default
                )
            self.assertFalse(self.output.exists())
        doc.scaffold(self.source, self.output, languages=["en"])
        (self.output / "README.md").write_text("Preserve this text")
        with self.assertRaisesRegex(ValueError, "DOCS_LANGUAGES_CONFLICT"):
            doc.scaffold(self.source, self.output, languages=["de"])
        self.assertEqual("Preserve this text", (self.output / "README.md").read_text())

    def test_selected_language_cannot_hide_broken_links(self):
        doc.scaffold(self.source, self.output, languages=["en"])
        for name in doc.page_layout(doc.language_policy(self.output)):
            path = self.output / name
            path.write_text(re.sub(r"\{\{[^}]+\}\}", "Fictional example.", path.read_text()))
        page = self.output / "README.md"
        page.write_text(page.read_text() + "\n[Accidental unselected language](README.de.md)\n")
        self.assertIn("missing link target", "\n".join(doc.validate(self.output)))

    def test_new_project_requires_language_decision_before_writes(self):
        with self.assertRaisesRegex(ValueError, "DOCS_LANGUAGES_UNSET"):
            doc.scaffold(self.source, self.output)
        self.assertFalse(self.output.exists())

    def installation_repo(self, origin="git@github.com:example/market.git"):
        repo, market = self.root / "repository", self.root / "market"
        (repo / "skills/one").mkdir(parents=True)
        (repo / "skills/one/SKILL.md").write_text("---\nname: one\ndescription: One.\n---\n")
        (repo / "plugin.json").write_text(
            json.dumps(
                {
                    "name": "demo",
                    "extensions": {"com.openai": {"interface": {"displayName": "Demo Tool"}}},
                }
            )
        )
        market.mkdir()
        (market / "marketplace.json").write_text(json.dumps({"name": "demo-market", "plugins": []}))
        subprocess.run(["git", "init", "-q", str(market)], check=True)
        if origin:
            subprocess.run(
                ["git", "-C", str(market), "remote", "add", "origin", origin], check=True
            )
        evidence = repo / ".project/plugins/plugin-manager"
        evidence.mkdir(parents=True)
        (evidence / "config.json").write_text(
            json.dumps({"schema_version": 2, "marketplace": {"name": "demo-market"}})
        )
        (evidence / "local.json").write_text(
            json.dumps({"schema_version": 1, "marketplace_path": "../market"})
        )
        self.give_icon(repo)
        return repo

    def unnamed_plugin(self, **market):
        """A plugin that was never set up: nothing in it names its marketplace."""
        repo = self.installation_repo(**market)
        shutil.rmtree(repo / ".project")
        return repo

    def test_a_given_marketplace_is_recorded_in_plugin_json_and_fills_the_page_from_then_on(
        self,
    ):  # R35
        repo = self.unnamed_plugin()
        self.assertEqual(
            ["id", "market", "url"], doc.scaffold(repo, repo, languages=["en"])["missing_facts"]
        )
        result = doc.run(repo, repo, marketplace="../market")
        self.assertEqual([], result["missing_facts"])
        self.assertIn("- plugin.json\n", result["result_message"])
        manifest = json.loads((repo / "plugin.json").read_text())
        self.assertEqual(
            {"name": "demo-market", "url": "https://github.com/example/market"},
            manifest["extensions"]["io.draftmode.marketplace"],
        )
        self.assertEqual(
            "Demo Tool", manifest["extensions"]["com.openai"]["interface"]["displayName"]
        )
        self.assertNotIn(
            "marketplace_url", json.loads((repo / "docs/documentation.json").read_text())
        )
        shutil.rmtree(self.root / "market")  # later runs need no checkout
        before = (repo / "plugin.json").read_bytes()
        again = doc.scaffold(repo, repo)
        self.assertEqual(([], False), (again["missing_facts"], again["marketplace_recorded"]))
        self.assertEqual(before, (repo / "plugin.json").read_bytes())
        self.assertIn(
            "/plugin install demo@demo-market", (repo / "docs/en/installation.md").read_text()
        )

    def test_a_marketplace_without_origin_is_recorded_by_name_and_the_address_stays_open(
        self,
    ):  # R35
        repo = self.unnamed_plugin(origin=None)
        result = doc.scaffold(repo, repo, languages=["en"], marketplace="../market")
        self.assertEqual(["url"], result["missing_facts"])
        self.assertEqual(
            {"name": "demo-market"},
            json.loads((repo / "plugin.json").read_text())["extensions"][
                "io.draftmode.marketplace"
            ],
        )

    def test_a_folder_that_is_no_marketplace_stops_before_anything_is_written(self):  # R35
        repo = self.unnamed_plugin()
        (self.root / "market/marketplace.json").unlink()
        before = {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
        with self.assertRaises(ValueError) as caught:
            doc.scaffold(repo, repo, languages=["en"], marketplace="../market")
        self.assertEqual("marketplace_missing", caught.exception.code)
        self.assertEqual(before, {str(p): p.read_bytes() for p in repo.rglob("*") if p.is_file()})

    def test_the_installation_page_is_filled_from_the_repository_facts_and_the_address_is_recorded(
        self,
    ):  # R35
        repo = self.installation_repo()
        result = doc.scaffold(repo, repo, languages=["en", "de"])
        self.assertEqual([], result["missing_facts"])
        self.assertEqual(
            "https://github.com/example/market",
            json.loads((repo / "docs/documentation.json").read_text())["marketplace_url"],
        )
        for language in ("en", "de"):
            text = (repo / "docs" / language / "installation.md").read_text()
            self.assertNotIn("{{", text)
            for line in (
                "/plugin marketplace add https://github.com/example/market",
                "/plugin install demo@demo-market",
                "codex plugin add demo@demo-market",
                "claude plugin marketplace update demo-market",
                "claude plugin uninstall demo@demo-market",
                "codex plugin remove demo@demo-market",
                "Demo Tool",
            ):
                self.assertIn(line, text, language)

    def marketplace_repo(self, name="demo-market", origin="git@github.com:example/own-market.git"):
        repo = self.root / name
        repo.mkdir()
        (repo / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": name,
                    "displayName": "Demo Market",
                    "owner": {"name": "Fixture"},
                    "plugins": [
                        {
                            "name": "demo",
                            "displayName": "Demo",
                            "description": "A fictional plugin.",
                            "repository": "https://github.com/example/demo.git",
                        }
                    ],
                }
            )
        )
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        if origin:
            subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", origin], check=True)
        self.give_icon(repo)
        return repo

    def test_a_marketplace_uses_its_own_origin_and_the_desktop_path_is_described_as_menu_steps(
        self,
    ):  # R35
        repo = self.marketplace_repo()
        doc.scaffold(repo, repo, languages=["en"])
        text = (repo / "docs/en/installation.md").read_text()
        self.assertIn("/plugin marketplace add https://github.com/example/own-market\n", text)
        self.assertEqual(
            "https://github.com/example/own-market",
            json.loads((repo / "docs/documentation.json").read_text())["marketplace_url"],
        )
        desktop = text.split("### Claude Desktop App")[1].split("### Claude CLI")[0]
        self.assertNotIn(
            "/plugin marketplace add", desktop
        )  # no command for a path that only exists in the interface
        self.assertIn("Aus einem Repository hinzufügen", desktop)
        self.assertIn(
            "The `/plugin` commands in the desktop app only open the plugin settings", desktop
        )

    def test_every_installation_page_describes_the_desktop_steps_only_as_menu_path_never_as_command(
        self,
    ):  # R35
        paths = {
            "en": {
                "Claude Desktop App": ("Plugins", "Marketplace"),
                "ChatGPT Desktop App": ("Integration", "Marketplace"),
            },
            "de": {
                "Claude Desktop App": ("Plugins", "Marketplace"),
                "ChatGPT Desktop App": ("Integration", "Marketplace"),
            },
        }
        commands = ("/plugin", "claude plugin", "codex plugin", "codex marketplace")
        for kind, repo in (
            ("plugin", self.installation_repo()),
            ("marketplace", self.marketplace_repo()),
        ):
            doc.scaffold(repo, repo, languages=["en", "de"])
            for language in ("en", "de"):
                text = (repo / "docs" / language / "installation.md").read_text()
                for heading, names in paths[language].items():
                    section = text.split("### " + heading)[1].split("\n### ")[0].split("\n## ")[0]
                    for name in names:
                        self.assertIn("**", section, (kind, language, heading))
                        self.assertIn(name, section, (kind, language, heading, name))
                    steps = "\n".join(
                        line for line in section.splitlines() if "`/plugin`" not in line
                    )  # the one sentence that says the commands do not work there
                    for command in commands:
                        self.assertNotIn(command, steps, (kind, language, heading, command))

    def test_the_concepts_page_is_the_same_text_for_both_kinds_and_only_the_navigation_differs(
        self,
    ):  # R36
        plugin = self.installation_repo()
        market = self.marketplace_repo()
        for language in ("en", "de"):
            for repo in (plugin, market):
                doc.scaffold(repo, repo, languages=[language])

            def body(repo):
                lines = (repo / "docs" / language / "concepts.md").read_text().splitlines()
                navigation = [line for line in lines if line.startswith(("[Home]", "[Start"))]
                return [line for line in lines if line not in navigation], navigation[0]

            with self.subTest(language=language):
                (plugin_body, plugin_nav), (market_body, market_nav) = body(plugin), body(market)
                self.assertEqual(plugin_body, market_body)
                for link in ("skills.md", "files.md"):
                    self.assertIn("(" + link + ")", plugin_nav)
                    self.assertNotIn("(" + link + ")", market_nav)
            for repo in (plugin, market):  # the next language starts from a fresh layout
                shutil.rmtree(repo / "docs")

    def test_the_development_page_is_one_text_per_kind_and_linked_from_every_page(self):  # R42
        for kind, make in (
            ("plugin", self.installation_repo),
            ("marketplace", self.marketplace_repo),
        ):
            first = make()
            with self.subTest(kind=kind):
                doc.scaffold(first, first, languages=["en", "de"])
                other = self.other_repo(kind)
                doc.scaffold(other, other, languages=["en", "de"])
                for language in ("en", "de"):
                    self.assertEqual(
                        (first / "docs" / language / "development.md").read_text(),
                        (other / "docs" / language / "development.md").read_text(),
                    )
                for page in [first / "README.md", *(first / "docs").rglob("*.md")]:
                    self.assertIn("development.md", page.read_text(), page.name)

    def test_the_shared_files_page_is_linked_from_every_plugin_page_and_not_from_a_marketplace(
        self,
    ):  # R46
        for kind, make, linked in (
            ("plugin", self.installation_repo, True),
            ("marketplace", self.marketplace_repo, False),
        ):
            repo = make()
            doc.scaffold(repo, repo, languages=["en", "de"])
            for language in ("en", "de"):
                pages = sorted((repo / "docs" / language).glob("*.md"))
                self.assertEqual(
                    linked, (repo / "docs" / language / "files.md").exists(), (kind, language)
                )
                self.assertTrue(pages)
                for page in pages:
                    with self.subTest(kind=kind, language=language, page=page.name):
                        navigation = next(
                            line
                            for line in page.read_text().splitlines()
                            if line.startswith("[Home]") or line.startswith("[Start")
                        )
                        self.assertEqual(linked, "(files.md)" in navigation)

    def test_the_shared_files_page_is_linked_from_the_readmes_and_every_subpage_of_a_plugin_only(
        self,
    ):  # R46
        for kind, make, linked in (
            ("plugin", self.installation_repo, True),
            ("marketplace", self.marketplace_repo, False),
        ):
            repo = make()
            doc.scaffold(repo, repo, languages=["en", "de"])
            pages = sorted([*repo.glob("README*.md"), *(repo / "docs").rglob("*.md")])
            self.assertIn("README.md", [page.name for page in pages])
            self.assertIn(
                "one.md" if kind == "plugin" else "concepts.md", [page.name for page in pages]
            )
            for page in pages:
                if page.name == "files.md":
                    continue
                with self.subTest(kind=kind, page=str(page.relative_to(repo))):
                    self.assertEqual(linked, "files.md" in page.read_text())

    def written_plugin(self):
        """A plugin with one skill and a completely written English documentation."""
        repo = self.installation_repo()
        doc.scaffold(repo, repo, languages=["en"])
        for path in [repo / "README.md", *(repo / "docs").rglob("*.md")]:
            path.write_text(
                re.sub(r"\{\{[^}]+\}\}", "Verified fictional example.", path.read_text())
            )
        return repo

    def test_the_skills_page_must_list_every_skill_with_its_link_and_the_subpages_must_match(
        self,
    ):  # R37
        repo = self.written_plugin()
        skills = repo / "docs/en/skills.md"
        original = skills.read_text()
        skills.write_text(original.replace("### one", ""))  # the skill is missing from the page
        self.assertIn(
            "docs/en/skills.md: the headings must be exactly those of the generated page",
            "\n".join(doc.validate(repo)),
        )
        skills.write_text(
            original.replace("](skills/one.md)", "]()")
        )  # the entry has no link to its page
        self.assertIn(
            "docs/en/skills.md: one is not linked to its page skills/one.md", doc.validate(repo)
        )
        skills.write_text(original)
        subpage = repo / "docs/en/skills/one.md"
        subpage.write_text(subpage.read_text() + "\n## Invented section\n\nText.\n")
        self.assertIn(
            "docs/en/skills/one.md: level-two headings must match outline order", doc.validate(repo)
        )

    def test_the_skills_page_takes_over_the_description_of_the_subpage_up_to_its_first_sub_heading(
        self,
    ):  # R34
        repo = self.installation_repo()
        (repo / "docs/en/skills").mkdir(parents=True)
        (repo / "docs/en/skills/one.md").write_text(
            "# One\n\n## Description\n\nFictional own description of one.\n\n### Detail\n\nNot part of the entry.\n\n## Workflow\n\nOther text.\n"
        )
        entry = doc.skill_entries(repo, "en", "demo", ["one"])
        self.assertIn("Fictional own description of one.", entry)
        self.assertNotIn("Not part of the entry.", entry)
        self.assertNotIn("Other text.", entry)
        self.assertNotIn("{{SKILL_1_1}}", entry)
        self.assertIn("`/demo:one` · Codex: `$demo:one`", entry)
        self.assertIn("(skills/one.md)", entry)

    def test_a_skill_subpage_without_a_skill_of_the_plugin_is_reported(self):  # R37
        repo = self.written_plugin()
        (repo / "docs/en/skills/ghost.md").write_text("# Ghost\n")
        self.assertIn(
            "docs/en/skills/ghost.md: no skill of the plugin has this name", doc.validate(repo)
        )

    def other_repo(self, kind):
        """A second repository of the kind with different names."""
        folder = self.root / ("other-" + kind)
        folder.mkdir()
        if kind == "plugin":
            (folder / "skills/two").mkdir(parents=True)
            (folder / "skills/two/SKILL.md").write_text("---\nname: two\ndescription: Two.\n---\n")
            (folder / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "other",
                        "extensions": {"com.openai": {"interface": {"displayName": "Other Tool"}}},
                    }
                )
            )
            self.give_icon(folder)
            return folder
        (folder / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "other-market",
                    "displayName": "Other Market",
                    "owner": {"name": "Fixture"},
                    "plugins": [],
                }
            )
        )
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        self.give_icon(folder)
        return folder

    def test_docs_answers_with_the_findings_in_order_then_one_status_line_and_with_nothing_open_only_that_line(
        self,
    ):  # R53
        repo = self.marketplace_repo(origin=None)
        message = doc.run(repo, repo, languages=["en"], message_language="en")["result_message"]
        headings = ["Created:", "Still to be written:", "Missing facts:"]
        positions = [message.index(heading) for heading in headings]
        self.assertEqual(sorted(positions), positions)
        self.assertIn("- marketplace address", message)
        self.assertIn('- README.md: "introduction"', message)
        last = message.split("\n\n")[-1]
        self.assertEqual(
            "Marketplace demo-market docs: 2 warnings", last
        )  # the status line closes the answer
        self.assertNotIn("Updated", message)
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "remote",
                "add",
                "origin",
                "https://github.com/example/own-market.git",
            ],
            check=True,
        )
        for page in [repo / "README.md", *(repo / "docs").rglob("*.md")]:
            page.write_text(
                re.sub(r"\{\{[^}]+\}\}", "Verified fictional example.", page.read_text())
            )
        self.assertIn(
            "Rewritten:\n- docs/en/installation.md",
            doc.run(repo, repo, message_language="en")["result_message"],
        )  # the address is now known
        self.assertEqual(
            "Marketplace demo-market docs: complete",
            doc.run(repo, repo, message_language="en")["result_message"],
        )
        self.assertEqual(
            "Marketplace demo-market Doku: vollständig",
            doc.run(repo, repo, message_language="de")["result_message"],
        )

    def test_an_unknown_address_is_reported_and_never_invented(self):  # R35
        repo = self.installation_repo(origin=None)
        result = doc.scaffold(repo, repo, languages=["en"])
        self.assertEqual(["url"], result["missing_facts"])
        text = (repo / "docs/en/installation.md").read_text()
        self.assertIn("(not set yet)", text)  # stated as open, reported, never invented
        self.assertNotIn("{{", text)
        self.assertIn("demo@demo-market", text)
        self.assertNotIn(
            "marketplace_url", json.loads((repo / "docs/documentation.json").read_text())
        )

    def test_the_recorded_address_wins_and_only_a_plain_github_address_is_accepted(self):  # R35
        repo = self.installation_repo()
        (repo / "docs").mkdir()
        manifest = repo / "docs/documentation.json"
        base = {
            "schema_version": 1,
            "documentation": {"languages": ["en"], "default_language": "en"},
        }
        manifest.write_text(
            json.dumps(dict(base, marketplace_url="https://github.com/other/place"))
        )
        doc.scaffold(repo, repo)
        self.assertIn(
            "marketplace add https://github.com/other/place",
            (repo / "docs/en/installation.md").read_text(),
        )
        for bad in (
            "https://user:pw@github.com/o/n",
            "git@github.com:o/n.git",
            "https://example.com/o/n",
        ):
            manifest.write_text(json.dumps(dict(base, marketplace_url=bad)))
            with self.assertRaisesRegex(ValueError, "DOCS_SETTINGS_UNSUPPORTED"):
                doc.language_policy(repo)

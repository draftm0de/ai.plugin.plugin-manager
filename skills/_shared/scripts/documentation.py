"""Inspect skill sources and scaffold/validate evidence-based GitHub documentation.

This helper never generates factual claims or executes the input skill.
"""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

REEXPORTED = (
    "FORMER_PAGES",
    "KINDS",
    "SECTION_LABELS",
    "anchors",
    "check_policy",
    "kind_of",
    "language_policy",
    "outline",
    "page_layout",
    "read_manifest",
    "readme_link",
    "repository_address",
    "safe_target",
    "say",
    "slug",
    "strict_json",
    "validate",
)


def __getattr__(name):
    """The documentation checks of verify/docs.py are offered here as well; they are looked up when first used, because this
    module imports its sibling modules only when it runs."""
    if name in REEXPORTED:
        from verify import docs

        return getattr(docs, name)
    raise AttributeError(name)  # caught here: the import system asks for an attribute


def failure(code, **facts):
    """A failure with a message code (see the generator's own `failure`); imported late, the generator imports this module."""
    from repo import failure as coded

    return coded(code, **facts)


def texts_of(action, *, ctx):
    """The texts for a check the calling code runs itself: its warnings name `action` (the check alone names verify)."""
    texts = copy.copy(ctx.texts)
    texts.action = action
    return texts


def one_line(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def skills_info(skills):
    """[(name, description)] from the frontmatter of each skill directory, in the order of the directories."""
    result = []
    for skill in skills:
        text = (Path(skill) / "SKILL.md").read_text(encoding="utf-8")
        front = (
            text.split("---", 2)[1]
            if text.startswith("---") and text.count("---") >= 2
            else ""
        )
        found = {
            key: re.search("^" + key + r":\s*(.+)$", front, re.MULTILINE)
            for key in ("name", "description")
        }
        name = (
            found["name"].group(1).strip().strip("\"'")
            if found["name"]
            else Path(skill).name
        )
        description = (
            found["description"].group(1).strip().strip("\"'")
            if found["description"]
            else ""
        )
        result.append((name, description))
    return result


def plugins_info(root):
    """[(name, description, link)] of the plugins a marketplace lists."""
    from verify.docs import readme_link, strict_json

    path = Path(root) / "marketplace.json"
    data = strict_json(path.read_text(encoding="utf-8"), str(path))
    result = []
    for entry in data.get("plugins", []):
        result.append(
            (
                entry.get("displayName") or entry.get("name", ""),
                entry.get("description", ""),
                readme_link(entry, path),
            )
        )
    return result


def skill_page(skill, number, policy, language, base=None, text=None, *, ctx):
    """The subpage of one skill; `text` fills its sections, else placeholders to author."""
    from verify.docs import SECTION_LABELS

    page = (
        (base or ctx.templates / "documentation" / "plugin")
        / "docs"
        / language
        / "skill.md"
    ).read_text(encoding="utf-8")
    if len(policy["languages"]) == 1:
        page = "\n".join(
            line
            for line in page.split("\n")
            if not ("Deutsch" in line and "English" in line and " | " in line)
        )
    if policy["default_language"] == "en":
        page = (
            page.replace("(../../../../../README.en.md)", "(../../../../../__EN__)")
            .replace("(../../../../../README.md)", "(../../../../../README.de.md)")
            .replace("__EN__", "README.md")
        )
    page = page.replace("{{SKILL_NAME}}", skill)
    for part in range(1, len(SECTION_LABELS[language]) + 1):
        page = page.replace(
            "{{SECTION_" + f"{part}" + "}}",
            text or "{{SKILL_" + f"{number}_{part}" + "}}",
        )
    return page


def origin_of(folder):
    """The GitHub address of the origin of a checkout, or None (read-only)."""
    from verify.docs import repository_address

    if not Path(folder).is_dir():
        return None
    try:
        out = subprocess.run(
            ["git", "-C", str(folder), "config", "--get", "remote.origin.url"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    return repository_address(out.stdout) if out.returncode == 0 else None


def local_json(path):
    from verify.docs import strict_json

    try:
        data = strict_json(Path(path).read_text(encoding="utf-8"), str(path))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


# the marketplace of a plugin stands in its plugin.json: the manifest format allows own data only below `extensions`
MARKETPLACE_KEY = "io.draftmode.marketplace"


def named_marketplace(manifest):
    """The marketplace a plugin.json names, as {name, url}; empty when it names none."""
    extensions = manifest.get("extensions")
    entry = extensions.get(MARKETPLACE_KEY) if isinstance(extensions, dict) else None
    named = (
        isinstance(entry, dict) and isinstance(entry.get("name"), str) and entry["name"]
    )
    return entry if named else {}


def marketplace_entry(folder):
    """What plugin.json records about the marketplace checked out in `folder` (read-only)."""
    if not (folder / "marketplace.json").is_file():
        raise failure("marketplace_missing", path=folder)
    name = local_json(folder / "marketplace.json").get("name")
    if not isinstance(name, str) or not name:
        raise failure("marketplace_unnamed", path=folder)
    url = origin_of(folder)
    return {"name": name, "url": url} if url else {"name": name}


def installation_facts(root, recorded=None, marketplace=None, *, entry=None, ctx):
    """What the installation page states (R35): marketplace address and name, plugin id and label; None where unknown.
    A plugin names its marketplace in plugin.json (`entry` replaces what stands there). Without that, the address is the
    recorded one, else the origin of the given marketplace checkout or of the one named in local.json of the running plugin
    (`ctx.plugin`), which also gives the name. A marketplace uses its own name and origin. Nothing is invented."""
    from verify.docs import kind_of, repository_address

    root = Path(root)
    facts = {
        "url": repository_address(recorded),
        "market": None,
        "id": None,
        "label": None,
    }
    if kind_of(root) == "marketplace":
        facts["market"] = local_json(root / "marketplace.json").get("name")
        facts["url"] = facts["url"] or origin_of(root)
        facts["id"] = "<plugin>@" + facts["market"] if facts["market"] else None
        facts["label"] = None
        return facts
    manifest = local_json(root / "plugin.json")
    name = manifest.get("name")
    interface = (
        manifest.get("extensions", {}).get("com.openai", {})
        if isinstance(manifest.get("extensions"), dict)
        else {}
    )
    facts["label"] = (interface.get("interface") or {}).get("displayName") or name
    named = entry or named_marketplace(manifest)
    if named:
        facts["market"] = named["name"]
        facts["url"] = repository_address(named.get("url")) or facts["url"]
        facts["id"] = name + "@" + facts["market"] if name else None
        return facts
    if not marketplace:
        local = local_json(root / ".plugins" / ctx.plugin / "local.json")
        checkout = local.get("marketplace_path")
        marketplace = root / checkout if checkout else None
    if marketplace:
        facts["market"] = facts["market"] or local_json(
            Path(marketplace) / "marketplace.json"
        ).get("name")
        facts["url"] = facts["url"] or origin_of(marketplace)
    facts["id"] = name + "@" + facts["market"] if name and facts["market"] else None
    return facts


def fill_installation(text, facts, language, *, ctx):
    """Replace the variables whose fact is known; an unknown one stays as a placeholder that validate reports."""
    marketplace_text = ctx.texts.section("files", language)["wanted_plugin"]
    values = {
        "MARKETPLACE_URL": facts.get("url"),
        "MARKETPLACE_NAME": facts.get("market"),
        "PLUGIN_ID": facts.get("id"),
        "PLUGIN_LABEL": facts.get("label")
        or (
            marketplace_text
            if facts.get("id", "") and facts["id"].startswith("<plugin>@")
            else None
        ),
    }
    for key, value in values.items():
        if value:
            text = text.replace("{{" + key + "}}", value)
    return text


# written anew by docs; the installation page of a plugin also carries the facts of its repository (R35)
GENERATED_PAGES = {
    "plugin": ("installation.md", "skills.md", "concepts.md"),
    "marketplace": ("installation.md", "concepts.md"),
}


def description_of(page, language):
    """The text of the section "Description" of a skill page up to the first sub-heading, with links as seen from skills.md."""
    from verify.docs import SECTION_LABELS

    section = re.split(rf"(?m)^## {SECTION_LABELS[language][0]}$", page, maxsplit=1)
    if len(section) != 2:
        return ""
    text = re.split(r"(?m)^(?:##|###) |^---$|^<hr>$", section[1], maxsplit=1)[0].strip()
    return re.sub(r"\]\((?!https?:|#|\.\./)", "](skills/", text).replace("](../", "](")


def skill_entries(root, language, plugin, skills, *, ctx):
    """One entry per skill: heading, call, its description and the link to its page. Every call names plugin and skill (R58)."""
    from verify.docs import DOCS, safe_target

    entries = []
    more = ctx.texts.section("files", language)["more"]
    for number, name in enumerate(skills, 1):
        page = safe_target(root, f"{DOCS}/{language}/skills/{name}.md")
        text = (
            description_of(page.read_text(encoding="utf-8"), language)
            if page.is_file()
            else ""
        )
        call = f"/{plugin}:{name}"
        entries.append(
            f"### {name}\n\n`{call}` · Codex: `${plugin}:{name}`\n\n{text or '{{SKILL_' + str(number) + '_1}}'}\n\n📖 [{call} – {more}](skills/{name}.md)"
        )
    return "\n\n".join(entries)


def generated_page(
    policy,
    language,
    kind,
    name,
    facts=None,
    unknown=False,
    root=None,
    skills=(),
    *,
    ctx,
):
    """A page docs creates itself: fixed text per kind; the installation page also gets the facts. A missing fact stays
    a placeholder (verify reports it) unless `unknown` states it as open."""
    page = template_text(f"docs/{language}/{name}", policy, kind=kind, ctx=ctx)
    if name == "skills.md":
        manifest = local_json(root / "plugin.json")
        plugin = manifest.get("name") or root.name
        label = (facts or {}).get("label") or plugin
        page = page.replace("{{PLUGIN_LABEL}}", label).replace(
            "{{SKILL_ENTRIES}}", skill_entries(root, language, plugin, skills, ctx=ctx)
        )
    if name == "installation.md":
        page = fill_installation(page, facts or {}, language, ctx=ctx)
    if unknown and name in ("installation.md", "skills.md"):
        # also the placeholder of a description that no skill page holds yet
        page = re.sub(
            r"\{\{[A-Z0-9_]+\}\}", ctx.texts.section("files", language)["not_set"], page
        )
    return page


class Journal:
    """What a write phase touches: a failure puts every file and folder back as it was (nothing is half written)."""

    def __init__(self):
        self.files = {}
        self.folders = []

    def make_folder(self, folder):
        missing = []
        while not folder.exists():
            missing.append(folder)
            folder = folder.parent
        for path in reversed(
            missing
        ):  # parent first, so that undoing in reverse removes the deepest folder first
            path.mkdir()
            self.folders.append(path)

    def write(self, target, content):
        if target not in self.files:
            self.files[target] = target.read_bytes() if target.is_file() else None
        self.make_folder(target.parent)
        target.write_bytes(content)

    def undo(self):
        for target, before in reversed(list(self.files.items())):
            if before is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(before)
        for folder in reversed(
            self.folders
        ):  # the deepest folder first, so that a parent is empty when its turn comes
            try:
                folder.rmdir()
            except OSError:
                pass


def write_generated_pages(
    output,
    policy=None,
    facts=None,
    unknown=False,
    skills=None,
    journal=None,
    *,
    replace=False,
    ctx,
):
    """Create or refresh the generated pages in every selected language; returns the files written. A failure puts back
    everything written so far (with a journal handed in, the caller does)."""
    owned = journal is None
    journal = Journal() if owned else journal
    try:
        return write_pages(
            Path(output).expanduser().resolve(),
            policy,
            facts,
            unknown,
            skills,
            journal,
            replace=replace,
            ctx=ctx,
        )
    except Exception:
        if owned:
            journal.undo()
        raise


def last_line(data):
    """The last line with text of a page: the footer that says the page is created by the documentation action."""
    lines = [
        line.strip()
        for line in data.decode("utf-8", "replace").splitlines()
        if line.strip()
    ]
    return lines[-1] if lines else ""


def render_generated_pages(root, policy, facts, unknown, skills, *, replace=False, ctx):
    """The generated pages of all languages, rendered without any write. A page at such a place that docs did not create is
    replaced only with `replace`, after the person's yes; else the failure names all of them in `foreign`."""
    from verify.docs import DOCS, kind_of, safe_target

    kind = kind_of(root)
    pages, foreign = {}, []
    for language in policy["languages"]:
        for name in GENERATED_PAGES[kind]:
            target = safe_target(root, f"{DOCS}/{language}/{name}")
            pages[target] = generated_page(
                policy, language, kind, name, facts, unknown, root, skills, ctx=ctx
            ).encode("utf-8")
            if target.is_file() and last_line(target.read_bytes()) != last_line(
                pages[target]
            ):
                foreign.append(target)
    if foreign and not replace:  # nothing is written by the caller before this check
        error = failure("page_not_generated", path=foreign[0])
        error.foreign = foreign
        raise error
    return pages


def write_pages(root, policy, facts, unknown, skills, journal, *, replace=False, ctx):
    from verify.docs import DOCS, kind_of, language_policy, read_manifest, safe_target

    policy = policy or language_policy(root)
    kind = kind_of(root)
    facts = facts or installation_facts(
        root, (read_manifest(root) or {}).get("marketplace_url"), ctx=ctx
    )
    if skills is None:
        skills = (
            [
                name
                for name, _ in skills_info(
                    sorted(p.parent for p in (root / "skills").glob("*/SKILL.md"))
                )
            ]
            if kind == "plugin"
            else []
        )
    written = []
    pages = render_generated_pages(
        root, policy, facts, unknown, skills, replace=replace, ctx=ctx
    )
    for language in policy["languages"]:
        for number, skill in enumerate(
            skills, 1
        ):  # a missing page of a skill is created once and then belongs to the person
            target = safe_target(root, f"{DOCS}/{language}/skills/{skill}.md")
            if not target.exists():
                journal.write(
                    target,
                    skill_page(skill, number, policy, language, ctx=ctx).encode(
                        "utf-8"
                    ),
                )
                written.append(str(target.relative_to(root)))
        for name in GENERATED_PAGES[kind]:
            target = safe_target(root, f"{DOCS}/{language}/{name}")
            content = pages[target]
            if not target.is_file() or target.read_bytes() != content:
                journal.write(target, content)
                written.append(str(target.relative_to(root)))
    return written


def fill_listings(text, language, skills=(), plugins=(), section_text=None, *, ctx):
    from verify.docs import DOCS

    more = ctx.texts.section("files", language)["more"]
    text = text.replace(
        "{{SKILL_FEATURES}}",
        "\n\n".join(
            "### :{}\n\n{}\n\n📖 [:{} – {}]({}/{}/skills/{}.md)".format(
                name,
                section_text or "{{FEATURE_" + str(number) + "}}",
                name,
                more,
                DOCS,
                language,
                name,
            )
            for number, (name, _) in enumerate(skills, 1)
        ),
    )
    return text.replace(
        "{{PLUGIN_FEATURES}}",
        "\n\n".join(
            "### {}\n\n{}\n\n📖 [{} – {}]({}#readme)".format(
                name,
                one_line(description) or "{{PLUGIN_" + str(number) + "}}",
                name,
                more,
                re.sub(r"\.git$", "", link),
            )
            for number, (name, description, link) in enumerate(plugins, 1)
        ),
    )


def template_text(template, policy, base=None, kind="plugin", *, ctx):
    text = ((base or ctx.templates / "documentation" / kind) / template).read_text(
        encoding="utf-8"
    )
    if len(policy["languages"]) == 1:
        text = "\n".join(
            line
            for line in text.split("\n")
            if not ("Deutsch" in line and "English" in line and " | " in line)
        )
        text = re.sub(r"\n{3,}", "\n\n", text)
    if policy["default_language"] == "en":
        # Rewrite only root README links; localized guide filenames remain stable.
        text = (
            text.replace("(README.en.md)", "(__EN_ROOT__)").replace(
                "(README.md)", "(README.de.md)"
            )
            if template.startswith("README")
            else text.replace(
                "(../../../../README.en.md)", "(../../../../__EN_ROOT__)"
            ).replace("(../../../../README.md)", "(../../../../README.de.md)")
        )
        text = text.replace("__EN_ROOT__", "README.md")
    return text


def source_skills(source):
    """Every skill directory the documentation reads: the skill folder itself when `source` is a standalone skill,
    else all skills of the repository (skills/*/SKILL.md). Documentation is never tied to one skill."""
    from verify.docs import read_manifest

    root = Path(source).expanduser().resolve()
    if not root.is_dir():
        raise failure(
            "folder_missing",
            detail="Source must be an accessible local directory",
            path=root,
        )
    if any(
        (root / old).exists() or (root / old).is_symlink()
        for old in (".claude/skills", ".agents/skills")
    ):
        raise failure(
            "old_layout",
            detail="Unsupported source layout: repository skills must be under skills/",
            path=root,
        )
    read_manifest(root)
    if (root / "SKILL.md").is_file():
        if any((root / name).exists() for name in ("plugin.json", "marketplace.json")):
            raise failure(
                "old_layout",
                detail="Unsupported root SKILL.md in product repository; use skills/",
                path=root,
            )
        if (root / "SKILL.md").read_text(encoding="utf-8").startswith("---\n"):
            return [root]
        raise failure(
            "old_layout",
            detail="Unsupported root SKILL.md pointer; select a current skill directory",
            path=root,
        )
    found = []
    for path in sorted((root / "skills").glob("*/SKILL.md")):
        resolved = path.parent.resolve()
        if path.parent.is_symlink() or not resolved.is_relative_to(
            (root / "skills").resolve()
        ):
            raise failure(
                "link_in_path",
                detail="Unsupported source layout: symlink source pointer",
                path=path,
            )
        if resolved not in found:
            found.append(resolved)
    if not found:
        raise failure(
            "no_skill",
            detail="No skill found: a repository needs skills/<name>/SKILL.md",
            path=root,
        )
    return found


EVIDENCE_FOLDERS = ("references", "flows", "scripts")
EVIDENCE_SUFFIXES = (".md", ".py", ".sh", ".json", ".yaml", ".yml")


def inspect(source):
    from verify.docs import strict_json

    root = Path(source).expanduser().resolve()
    skills = source_skills(root)
    standalone = skills == [root]
    base = root
    evidence = []
    for skill in skills:
        prefix = skill.relative_to(base)
        evidence.append(str(prefix / "SKILL.md") if not standalone else "SKILL.md")
        for folder in EVIDENCE_FOLDERS:
            if not (skill / folder).is_dir():
                continue
            for path in sorted((skill / folder).rglob("*")):
                relative = path.relative_to(skill)
                if (
                    path.is_file()
                    and not path.is_symlink()
                    and not any(
                        part.startswith(".") or part == "__pycache__"
                        for part in relative.parts
                    )
                    and path.suffix in EVIDENCE_SUFFIXES
                ):
                    evidence.append(
                        str(relative) if standalone else str(prefix / relative)
                    )
    if (
        not standalone
        and (root / "SCOPE.md").is_file()
        and not (root / "SCOPE.md").is_symlink()
    ):
        evidence.append(
            "SCOPE.md"
        )  # the goal of the plugin is a documentation source too
    name = skills[0].name
    if standalone:
        match = re.search(
            r"^name:\s*(.+)$",
            (root / "SKILL.md").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        name = match.group(1).strip("\"'") if match else root.name
    elif (root / "plugin.json").is_file():
        try:
            name = (
                strict_json(
                    (root / "plugin.json").read_text(encoding="utf-8"),
                    str(root / "plugin.json"),
                ).get("name")
                or root.name
            )
        except (ValueError, OSError, AttributeError):
            name = root.name
    else:
        name = root.name if len(skills) > 1 else skills[0].name
    return {
        "skills": [str(skill) for skill in skills],
        "name": name,
        "evidence_files": evidence,
        "source_executed": False,
    }


def scaffold(
    source,
    output,
    title=None,
    languages=None,
    default_language=None,
    message_language=None,
    *,
    replace_foreign=False,
    marketplace=None,
    ctx,
):
    from verify.docs import (
        DOCS,
        kind_of,
        language_policy,
        page_layout,
        read_manifest,
        safe_target,
        strict_json,
    )

    root = Path(output).expanduser().resolve()
    source_root = Path(source).expanduser().resolve()
    kind = kind_of(source_root)
    skills, plugins = [], []
    if kind == "marketplace":
        data = strict_json(
            (source_root / "marketplace.json").read_text(encoding="utf-8"),
            str(source_root / "marketplace.json"),
        )
        info = {
            "name": data.get("displayName") or data.get("name") or source_root.name,
            "skills": [],
        }
        plugins = plugins_info(source_root)
    else:
        info = inspect(source)
        skills = skills_info(info["skills"])
    if any(root.is_relative_to(Path(skill)) for skill in info["skills"]):
        raise failure(
            "output_in_source",
            detail="Write documentation outside the distributable source skill",
        )
    for skill in info[
        "skills"
    ]:  # a skill inside the output repository must lie under skills/
        inside = (
            Path(skill).relative_to(root).parts
            if Path(skill).is_relative_to(root)
            else None
        )
        if inside is not None and (
            not inside or inside[0] != "skills" or ".." in inside
        ):
            raise failure(
                "old_layout",
                detail="Unsupported source layout: repository skills must be under skills/",
                path=root,
            )
    plans = []
    manifest_path = safe_target(root, f"{DOCS}/documentation.json")
    manifest = read_manifest(root)
    policy = language_policy(root, languages, default_language)
    entry, declared, plugin_file = None, None, None
    if marketplace and kind == "plugin":
        entry = marketplace_entry(
            (source_root / Path(marketplace).expanduser()).resolve()
        )
        plugin_file = safe_target(source_root, "plugin.json")
        data = strict_json(plugin_file.read_text(encoding="utf-8"), str(plugin_file))
        if named_marketplace(data) != entry:
            data.setdefault("extensions", {})[MARKETPLACE_KEY] = entry
            declared = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode(
                "utf-8"
            )
    facts = installation_facts(
        source_root, (manifest or {}).get("marketplace_url"), entry=entry, ctx=ctx
    )
    # an address that plugin.json holds is not stored a second time
    in_manifest = kind == "plugin" and bool(
        entry or named_marketplace(local_json(source_root / "plugin.json"))
    )
    recorded = None  # the address is recorded once, in a new and in an existing manifest alike (R35)
    if not manifest:
        manifest = {"schema_version": 1, "documentation": policy}
        if facts["url"] and not in_manifest:
            manifest["marketplace_url"] = facts["url"]
        plans.append(
            (
                manifest_path,
                (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(),
            )
        )
    elif facts["url"] and not in_manifest and "marketplace_url" not in manifest:
        recorded = dict(manifest, marketplace_url=facts["url"])
    for name, (template, _, language) in page_layout(policy, kind).items():
        target = safe_target(root, name)
        if target.exists() and not target.is_file():
            raise failure(
                "wrong_type", detail=f"Expected a file: {target}", path=target
            )
        if name.endswith(tuple("/" + page for page in GENERATED_PAGES[kind])):
            continue  # generated below, also when it already exists
        if not target.exists():
            text = template_text(template, policy, kind=kind, ctx=ctx)
            text = fill_listings(
                text.replace("{{TITLE}}", title or info["name"]),
                language,
                skills,
                plugins,
                ctx=ctx,
            )
            if name.endswith("/installation.md"):
                text = fill_installation(text, facts, language, ctx=ctx)
            plans.append((target, text.encode("utf-8")))
    render_generated_pages(
        root,
        policy,
        facts,
        True,
        [name for name, _ in skills],
        replace=replace_foreign,
        ctx=ctx,
    )  # a foreign generated page stops the run before the first write
    journal = Journal()
    try:
        for target, content in plans:
            if (
                target.exists()
            ):  # a page that appeared meanwhile is a foreign file: never overwritten
                raise failure("existing_differs", path=target)
            journal.write(target, content)
        if declared is not None:
            journal.write(plugin_file, declared)
        if recorded is not None:
            journal.write(
                manifest_path,
                (json.dumps(recorded, ensure_ascii=False, indent=2) + "\n").encode(
                    "utf-8"
                ),
            )
        generated = write_generated_pages(
            root,
            policy,
            facts,
            unknown=True,
            skills=[name for name, _ in skills],
            journal=journal,
            replace=replace_foreign,
            ctx=ctx,
        )
    except Exception:
        journal.undo()
        raise
    return {
        "created": [str(p.relative_to(root)) for p, _ in plans] + generated,
        "existing_pages_preserved": True,
        "marketplace_recorded": declared is not None,
        "missing_facts": sorted(
            key for key in ("url", "market", "id") if not facts.get(key)
        ),
        "next": ctx.texts.section(
            "docs_notes", operator_language(root, message_language)
        )["next"],
    }


# the warnings of the check and the answer of docs speak the language of the call, from the same texts
def operator_language(root, requested=None):
    """The requested language, else the one saved in the repository, else English; never guessed. The primary language of a
    tag counts (de-AT is German)."""
    from messages.base import pick_language

    return pick_language(
        requested or local_json(Path(root) / ".plugins/operator.json").get("language")
    )


def open_section_pattern(texts, language):
    """The pattern of a finding about a section that is still to be written, built from its wording in the language: group 1 is the page,
    group 2 the heading (the wording after it, a hint, may follow)."""
    template = re.escape(texts.findings(language)["docs_section_open"])
    return re.compile(
        "^"
        + template.replace(re.escape("{name}"), "(.+?)").replace(
            re.escape("{heading}"), "(.+?)"
        )
    )


def result_message(root, created, updated, warnings, missing_facts, language, *, ctx):
    """The finished answer of docs: only what happened and what is open, then one status line."""
    from verify.docs import DOCS, SECTION_LABELS, kind_of, say

    own = ctx.texts.section("docs", language)
    words, kind = own["report"], kind_of(root)
    # skills.md only repeats what is open as the description of a skill page of the same language; without such a section its own warning stays
    opened = open_section_pattern(ctx.texts, language)
    still_open = set()
    for warning in warnings:
        section, page = (
            opened.match(warning),
            re.match("^" + re.escape(DOCS) + r"/(\w+)/skills/", warning),
        )
        if (
            section
            and page
            and page[1] in SECTION_LABELS
            and section[2] == SECTION_LABELS[page[1]][0]
        ):
            still_open.add(page[1])
    warnings = [
        warning
        for warning in warnings
        if not any(
            warning
            == say(
                ctx.texts,
                language,
                "docs_placeholders",
                name=f"{DOCS}/{code}/skills.md",
            )
            for code in still_open
        )
    ]
    manifest = local_json(
        root / ("plugin.json" if kind == "plugin" else "marketplace.json")
    )
    sections, notes = {}, []
    for warning in warnings:
        found = opened.match(warning)
        hint = (
            warning[found.end() :].lstrip(":").strip() if found else ""
        )  # what belongs into the section (R37), as the check words it
        sections.setdefault(found[1], []).append(
            f'"{found[2]}"' + (f" ({hint})" if hint else "")
        ) if found else notes.append(warning)
    blocks = [
        words[key] + "\n" + "\n".join("- " + line for line in lines)
        for key, lines in (
            ("updated", sorted(updated)),
            ("created", sorted(created)),
            (
                "open",
                [page + ": " + "; ".join(names) for page, names in sections.items()],
            ),
            ("facts", [own["fact_names"].get(fact, fact) for fact in missing_facts]),
            ("notes", notes),
        )
        if lines
    ]
    count = len(warnings) + len(missing_facts)
    status = words["complete" if not count else "one" if count == 1 else "many"]
    blocks.append(
        status.format(
            kind=kind.title(), name=manifest.get("name") or root.name, count=count
        )
    )
    return "\n\n".join(blocks)


def foreign_question(root, pages, language, *, ctx):
    """The answer of docs when files stand where it writes its own pages: the question whether to delete them, and what to
    say on a no. Nothing was written."""
    from verify.docs import DOCS

    words = ctx.texts.section("docs", language)["foreign"]
    names = [page.relative_to(root).as_posix() for page in pages]
    listed = "\n".join("- " + name for name in names)
    declined = words["declined"].format(files=listed)
    if (
        root / DOCS / "documentation.json"
    ).is_file():  # only then verify checks the pages
        declined += "\n\n" + words["verify"]
    return {
        "foreign_pages": names,
        "question": words["question"].format(files=listed),
        "choices": [words["yes"], words["no"]],
        "declined_message": declined,
    }


def run(
    source,
    output,
    title=None,
    languages=None,
    default_language=None,
    message_language=None,
    *,
    replace_foreign=False,
    marketplace=None,
    ctx,
):
    """What the docs skill does in one call: generate and create, check, and say it in one finished message."""
    from verify.docs import DOCS, kind_of, validate

    root = Path(output).expanduser().resolve()
    before = {
        path.relative_to(root).as_posix()
        for path in [*root.glob("*.md"), *(root / DOCS).rglob("*.md")]
    }
    try:
        result = scaffold(
            source,
            output,
            title,
            languages,
            default_language,
            message_language,
            marketplace=marketplace,
            replace_foreign=replace_foreign,
            ctx=ctx,
        )
    except ValueError as exc:
        if not getattr(exc, "foreign", None):
            raise
        language = operator_language(root, message_language)
        return foreign_question(root, exc.foreign, language, ctx=ctx)
    pages = [name for name in result["created"] if name.endswith(".md")]
    language = operator_language(root, message_language)
    warnings = validate(root, language, texts=texts_of("docs", ctx=ctx))
    facts = (
        result["missing_facts"]
        if kind_of(root) == "plugin"
        else [fact for fact in result["missing_facts"] if fact != "id"]
    )
    message = result_message(
        root,
        [name for name in pages if name not in before],
        [name for name in pages if name in before]
        + (["plugin.json"] if result["marketplace_recorded"] else []),
        warnings,
        facts,
        language,
        ctx=ctx,
    )
    return dict(result, warnings=warnings, result_message=message)


def add_arguments(parser):
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("scaffold")
    create.add_argument("--source", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--title")
    create.add_argument("--languages", nargs="+", choices=("de", "en"))
    create.add_argument("--default-language", choices=("de", "en"))
    create.add_argument(
        "--marketplace",
        type=Path,
        help="Folder of the marketplace; recorded in plugin.json",
    )
    create.add_argument(
        "--replace-foreign",
        action="store_true",
        help="Only after the person's yes: delete the files docs did not create where it writes its pages",
    )
    check_parser = sub.add_parser("validate")
    check_parser.add_argument("--output", type=Path, required=True)


def operate(args, language, out, *, ctx):
    """Prints the result; returns the exit status (a validation with findings is a result, not a failure)."""
    from verify.docs import validate

    if args.command == "scaffold":
        result = run(
            args.source,
            args.output,
            args.title,
            args.languages,
            args.default_language,
            language,
            marketplace=args.marketplace,
            replace_foreign=args.replace_foreign,
            ctx=ctx,
        )
        out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return 0
    language = operator_language(args.output, language)
    errors = validate(args.output, language, texts=texts_of("docs", ctx=ctx))
    out.write(
        json.dumps(
            {
                "valid": not errors,
                "errors": errors,
                "scope": ctx.texts.section("docs_notes", language)["scope"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return 0  # every finding is a warning (R37, R53): it is reported in the answer, never as a failed run


def main(argv, ctx):
    from messages import base as messages

    return messages.run(
        "docs",
        argv,
        ctx.plugin,
        sys.stdout,
        sys.stderr,
        add_arguments,
        lambda args, language, out: operate(args, language, out, ctx=ctx),
        ctx.texts,
        saved_language=lambda args: operator_language(args.output),
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent / "verify"))
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager/ensure")
    )
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "_plugins/plugin-manager")
    )
    from runtime_context import resolve

    sys.exit(main(sys.argv[1:], resolve(__file__)))

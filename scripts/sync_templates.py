"""Write the copies that setup rolls out, from their originals: the modules and the communication standard
(skills/_shared/references/style.md) into the templates, make.mk and its tools into the templates and into .plugins/
of this repository, and the tools and Makefile templates of a marketplace into its templates. Edit an original, then run `make sync-templates`."""

import ast
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = "skills/setup/templates/sync"
MARKETPLACE = "skills/setup/templates/marketplace"  # what setup rolls out into a marketplace
MODULES = "skills/_plugins/plugin-manager"
STANDARD = (
    "skills/_shared/references/style.md"  # the communication standard, a copy of it is delivered
)
HOME = ".plugins/plugin-manager"
TOOLS = HOME + "/tools"
SCRIPTS = "skills/_shared/scripts"
PLUGIN_TOOLS = (
    "verify/common.py",
    "verify/docs.py",
    "verify/metadata.py",
    "verify/structure.py",
)
MARKETPLACE_TOOLS = (
    *PLUGIN_TOOLS,  # metadata.py reads the plugins that are packaged
    "marketplace/local_plugins.py",
    "marketplace/marketplace.py",
    "marketplace/plugin_payload.py",
)
TEXTS = "skills/_shared/messages/verify"
LANGUAGE_FILES = ("de.json", "en.json", "neutral.json")


def module_files():
    """{target: content} of the modules."""
    found = {}
    for module in ("messages", "ensure"):
        folder = ROOT / MODULES / module
        for path in [
            *folder.glob("*.py"),
            folder / "README.md",
            *folder.glob("texts/*.json"),
        ]:
            relative = path.relative_to(ROOT).as_posix()
            found[TEMPLATES + "/" + relative] = path.read_bytes()
    return found


def tool_files(names):
    """{path in a repository: content} of the tools make.mk runs, `names` being the scripts among them."""
    code = {name: ROOT / SCRIPTS / name for name in names}
    code["messages/base.py"] = ROOT / MODULES / "messages/base.py"
    found = {TOOLS + "/" + name: path.read_bytes() for name, path in code.items()}
    for name in LANGUAGE_FILES:
        relative = "messages/texts/" + name
        found[TOOLS + "/" + relative] = (ROOT / MODULES / relative).read_bytes()
    used = constants(code.values())
    for name in LANGUAGE_FILES:
        texts = json.loads((ROOT / TEXTS / name).read_text(encoding="utf-8"))
        found[TOOLS + "/texts/" + name] = (
            json.dumps(needed(name, texts, used), ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
    return found


def constants(paths):
    """Every text constant in the code: a message code the code can name is one of them."""
    return {
        node.value
        for path in paths
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def needed(name, texts, used):
    """The part of the verification catalog that the tools use."""
    if name == "neutral.json":
        commands = {code: lines for code, lines in texts["commands"].items() if code in used}
        return {
            "commands": commands,
            "local_configuration": texts["local_configuration"],
        }
    failures = {code: entry for code, entry in texts["failures"].items() if code in used}
    return {"failures": failures, "findings": texts["findings"]}


def expected():
    """{path in this repository: content} of every copy. Each make.mk has its original in the templates, the Makefile
    templates of a marketplace are those of a plugin."""
    found = module_files()
    found[TEMPLATES + "/" + STANDARD] = (ROOT / STANDARD).read_bytes()
    for relative, content in tool_files(PLUGIN_TOOLS).items():
        found[TEMPLATES + "/" + relative] = found[relative] = content
    for relative, content in tool_files(MARKETPLACE_TOOLS).items():
        found[MARKETPLACE + "/sync/" + relative] = content
    for kind in ("seed", "section"):
        found[MARKETPLACE + "/" + kind + "/Makefile"] = (
            ROOT / "skills/setup/templates" / kind / "Makefile"
        ).read_bytes()
    found[HOME + "/make.mk"] = (ROOT / TEMPLATES / HOME / "make.mk").read_bytes()
    return found


def main():
    files = expected()  # every original is read before the first copy is removed
    for folder in (
        TEMPLATES + "/" + MODULES,
        TEMPLATES + "/" + TOOLS,
        MARKETPLACE + "/sync/" + TOOLS,
        TOOLS,
    ):
        shutil.rmtree(ROOT / folder, ignore_errors=True)
    for relative, content in files.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()

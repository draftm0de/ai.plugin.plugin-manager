"""The files that setup rolls out into another plugin: the modules (on request), and into its repository the rules, make.mk with its
tools and the section of the Makefile."""

MODULES = "skills/_plugins/plugin-manager"
FOLDER = MODULES + "/ensure"
MESSAGES = MODULES + "/messages"
LOCAL_ONLY = tuple(
    MODULES + "/" + name
    for name in (
        "bundle.json",
        "run.py",
        "plugin_manager/__init__.py",
        "plugin_manager/context.py",
        "plugin_manager/paths.py",
        "plugin_manager/catalog.py",
        "plugin_manager/commands.py",
        "plugin_manager/engine.py",
        "plugin_manager/texts/de.json",
        "plugin_manager/texts/en.json",
        "USAGE.md",
    )
)
PROVISIONING_FILES = tuple(
    MODULES + "/plugin_manager/provisioning/" + name
    for name in ("__init__.py", "source.py", "cli.py", "README.md")
)
RUNTIME = tuple(
    MODULES + "/" + name
    for name in (
        "ensure/README.md",
        "ensure/ensure.py",
        "ensure/runtime_context.py",
        "ensure/texts/de.json",
        "ensure/texts/en.json",
        "messages/README.md",
        "messages/base.py",
        "messages/texts/de.json",
        "messages/texts/en.json",
        "messages/texts/neutral.json",
    )
)
MESSAGES_FILES = tuple(name for name in RUNTIME if name.startswith(MESSAGES + "/"))
ENSURE_FILES = tuple(name for name in RUNTIME if name.startswith(FOLDER + "/"))
STANDARD = (
    "skills/_shared/references/style.md"  # the communication standard, delivered like a module file
)
RULES_FOLDER = ".plugins/plugin-manager/rules"
RULES = (RULES_FOLDER + "/general.md", RULES_FOLDER + "/python.md")
MODULE_RULE = RULES_FOLDER + "/messages.md"  # belongs to the module messages, delivered with it
MAKE_FILE = ".plugins/plugin-manager/make.mk"
TOOLS_FOLDER = ".plugins/plugin-manager/tools"
TOOLS = tuple(
    TOOLS_FOLDER + "/" + name
    for name in (
        "messages/base.py",
        "messages/texts/de.json",
        "messages/texts/en.json",
        "messages/texts/neutral.json",
        "texts/de.json",
        "texts/en.json",
        "texts/neutral.json",
        "verify/common.py",
        "verify/docs.py",
        "verify/metadata.py",
        "verify/structure.py",
    )
)

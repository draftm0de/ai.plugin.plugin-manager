"""The files that setup rolls out into another plugin: the modules, and the rules into its repository."""

MODULES = "skills/_plugins/plugin-manager"
FOLDER = MODULES + "/ensure"
MESSAGES = MODULES + "/messages"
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
RULES_FOLDER = ".plugins/plugin-manager/rules"
RULES = (RULES_FOLDER + "/general.md", RULES_FOLDER + "/python.md")

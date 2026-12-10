"""The files of ensure that setup rolls out into another plugin."""

FOLDER = "skills/_plugins/plugin-manager/ensure"
RUNTIME = tuple(
    FOLDER + "/" + name
    for name in (
        "ensure.py",
        "messages_base.py",
        "runtime_context.py",
        "texts/de.json",
        "texts/en.json",
        "texts/neutral.json",
    )
)

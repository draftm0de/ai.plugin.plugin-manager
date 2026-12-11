# Targets of the Plugin Manager. setup replaces this file and the folder tools/: change nothing here.
# They need Python 3.10 or newer, not the Plugin Manager.

# An included file never decides what `make` without a target does: the default goal is the same after it as before.
PLUGIN_MANAGER_DEFAULT_GOAL := $(.DEFAULT_GOAL)

PYTHON ?= python3
SOURCE ?= .
PLUGIN_MANAGER_TOOLS := .plugins/plugin-manager/tools

.PHONY: sync check verify sync-plugin-manager check-plugin-manager verify-plugin-manager

# A shared target runs what every plugin attaches to it; it has no recipe of its own.
sync: sync-plugin-manager
check: check-plugin-manager
verify: verify-plugin-manager

# Generate the committed host metadata from plugin.json.
sync-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/metadata.py sync --source "$(SOURCE)"

# Check that metadata; writes nothing.
check-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/metadata.py check --source "$(SOURCE)"

# Check structure and documentation; writes nothing.
verify-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/structure.py --source "$(SOURCE)"
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/docs.py --source "$(SOURCE)"

.DEFAULT_GOAL := $(PLUGIN_MANAGER_DEFAULT_GOAL)

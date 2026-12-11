# Targets of the Plugin Manager. setup replaces this file and the folder tools/: change nothing here.
# They need Python 3.10 or newer, not the Plugin Manager.

# An included file never decides what `make` without a target does: the default goal is the same after it as before.
PLUGIN_MANAGER_DEFAULT_GOAL := $(.DEFAULT_GOAL)

PYTHON ?= python3
SOURCE ?= .
TARGET ?= claude
DRY_RUN ?= 0
PLUGIN_MANAGER_TOOLS := .plugins/plugin-manager/tools

.PHONY: sync check verify install-local sync-plugin-manager check-plugin-manager verify-plugin-manager install-local-plugin-manager

# A shared target runs what every plugin attaches to it; it has no recipe of its own.
sync: sync-plugin-manager
check: check-plugin-manager
verify: verify-plugin-manager
install-local: install-local-plugin-manager

# Generate the committed host catalogs from marketplace.json.
sync-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/marketplace/marketplace.py sync --source "$(SOURCE)"

# Check those catalogs; writes nothing.
check-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/marketplace/marketplace.py check --source "$(SOURCE)"

# Check structure and documentation; writes nothing.
verify-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/structure.py --source "$(SOURCE)"
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/verify/docs.py --source "$(SOURCE)"

# Install the local checkouts named in .local/marketplace.json, TARGET=claude|codex; DRY_RUN=1 only builds the packages.
# Then open a new host session.
install-local-plugin-manager:
	$(PYTHON) -B $(PLUGIN_MANAGER_TOOLS)/marketplace/local_plugins.py install-local --source "$(SOURCE)" --target "$(TARGET)" $(if $(filter 1,$(DRY_RUN)),--dry-run,)

.DEFAULT_GOAL := $(PLUGIN_MANAGER_DEFAULT_GOAL)

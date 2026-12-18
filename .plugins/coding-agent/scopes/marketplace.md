# marketplace

Define marketplace contents, templates and tools, synchronise host catalogs, package local plugins and install a development marketplace.

- status: approved

<a id="marketplace-files"></a>
## Supply the marketplace Make integration

- status: approved
- realised: yes
- evidence: AGENTS.md; skills/setup/flows/marketplace.md; skills/setup/templates/marketplace/sync/.plugins/plugin-manager/make.mk

A marketplace has its own templates under `skills/setup/templates/marketplace/`. Its Make targets provide [catalog sync and check](marketplace.md#catalog-sync), [verification](verify.md#check-entry) and [local installation](marketplace.md#host-installation). The [setup flow](setup.md#setup-flows) uses the marketplace variant of [provisioning](provisioning.md#change-plan). The managed Make fragment and tools can be replaced. Only the managed section of an existing Makefile changes. Plugin skill modules and rules are outside this inventory.

<a id="marketplace-sources"></a>
## Refresh the marketplace templates

- status: observed
- realised: yes
- evidence: scripts/sync_templates.py; skills/setup/templates/marketplace/sync/.plugins/plugin-manager/make.mk; skills/setup/templates/marketplace/seed/Makefile; skills/setup/templates/marketplace/section/Makefile

Keep the marketplace make.mk original in its own sync tree. The synchronizer derives the seed and section Makefiles from the corresponding plugin templates. It copies the shared check scripts, including metadata support for packaging, plus catalog, local installation and payload scripts. Tools include the message renderer and required texts. Follow the [source and sync rule](plugin.md#delivered-copies).

<a id="catalog-sync"></a>
## Synchronise a marketplace checkout

- status: observed
- realised: yes
- evidence: skills/_shared/scripts/marketplace/marketplace.py; skills/setup/templates/marketplace/sync/.plugins/plugin-manager/make.mk; skills/_shared/scripts/verify/common.py

The [marketplace Make targets](marketplace.md#marketplace-files) call `marketplace.py sync` and `marketplace.py check`. The tool reads `marketplace.json`, validates the marketplace and plugin entries and derives `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`. Check reports missing or differing catalogs as `CATALOG_STALE` without rewriting them. Sync writes changed catalogs. Neither command installs or publishes.

[Local installation](marketplace.md#local-packages) reuses the expected catalogs for a separate development marketplace. Failures use the shared [message renderer](messages.md#texts-in-catalogues).

<a id="local-packages"></a>
## Build a development snapshot

- status: observed
- realised: yes
- evidence: skills/_shared/scripts/marketplace/local_plugins.py; skills/_shared/scripts/marketplace/plugin_payload.py; skills/_shared/scripts/marketplace/marketplace.py; skills/_shared/scripts/verify/metadata.py

From a marketplace, `make install-local` uses the ignored `.local/marketplace.json` sources to locate each checkout in the [catalog](marketplace.md#catalog-sync). It checks plugin identity and repository, packages the working tree including local edits, and creates a separate marketplace with the `-dev` suffix. Packaging uses [plugin metadata](plugin.md#plugin-sync).

<a id="host-installation"></a>
## Distinguish a snapshot from host installation

- status: observed
- realised: yes
- evidence: skills/setup/templates/marketplace/sync/.plugins/plugin-manager/make.mk; skills/_shared/scripts/marketplace/local_plugins.py; .plugins/coding-agent/make.mk

Claude is the default. Use `TARGET=codex` for Codex. Even with `DRY_RUN=1` the command writes the snapshot under `dist/local-development/` and returns the planned commands. It skips host commands in that mode. A real run adds the development marketplace and installs its plugins through the selected host CLI. Open a new session to use them. Failures use the [message renderer](messages.md#texts-in-catalogues).

This is an explicit operator action in the [marketplace](marketplace.md#marketplace-files). It does not publish or commit. The Coding Agent's `make local-setup` prepares a development environment separately.

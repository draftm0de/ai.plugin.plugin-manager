# plugin

Define plugin contents, templates, rules, optional modules and tools, and synchronise host metadata from the plugin manifest.

- status: approved

<a id="delivered-copies"></a>
## Maintain plugin files at their sources

- status: approved
- realised: yes
- evidence: AGENTS.md; scripts/sync_templates.py; skills/setup/templates/sync/.plugins/plugin-manager/make.mk; skills/setup/templates/seed/Makefile; skills/setup/templates/section/Makefile; tests/contracts/test_ensure_delivery.py; tests/contracts/test_communication_standard.py

The plugin templates supply the Makefile seed and managed section, the plugin-specific `make.mk`, tools and rules. The Make integration exposes [metadata sync and check](plugin.md#plugin-sync) and [verification](verify.md#check-entry). Keep shared recipes in the sync template with method names ending in `-plugin-manager`. The tools bundle verification scripts and the message renderer with the texts they use. That private tool bundle does not opt a plugin into the optional skill module.

Change originals only. Run `make sync-templates` after changing those originals, make.mk or texts used by the checks. It refreshes derived templates and the local managed copies. Never hand-edit `.plugins/plugin-manager/make.mk` or its tools. Delivery contracts compare copies against originals.

<a id="module-rules"></a>
## Include optional modules and their rules conditionally

- status: approved
- realised: yes
- evidence: skills/setup/templates/sync/.plugins/plugin-manager/rules/general.md; skills/setup/templates/sync/.plugins/plugin-manager/rules/python.md; skills/setup/templates/sync/.plugins/plugin-manager/rules/messages.md; tests/contracts/test_delivered_rules.py; tests/integration/ensure/test_ensure_modules.py

The old default rollout of messages and ensure was superseded. Deliver them only on request or to maintain existing modules, including the [dependency of ensure on messages](provisioning.md#ensure-uses-messages). Each has a README. The sync template rules directory is the sole source of delivered rules.

General and Python rules remain module-neutral. They prohibit fixed user text in code and require failure and stop messages to follow the [standard](messages.md#communication-standard). They prescribe no module and include no module path or quoted module name. Create the detailed `messages.md` rule when the messages folder exists or the plan includes messages, including via ensure. Keep and update an existing rule even if the module is absent. Never remove it. Existing plugins keep their delivered rules until setup updates them.

<a id="standard-delivery"></a>
## Ship the standard to every plugin

- status: approved
- realised: yes
- evidence: skills/_shared/references/style.md; scripts/sync_templates.py; skills/setup/scripts/create.py; skills/skill/scripts/skill.py; skills/_plugins/plugin-manager/ensure/ensure.py; tests/contracts/test_communication_standard.py; tests/integration/ensure/test_ensure_versioned.py

The [original](messages.md#communication-standard) carries `standard-version: 1` within the first five lines. Sync derives the copy under `skills/setup/templates/sync/skills/_shared/references/`. The contract checks equality. A [new plugin](setup.md#setup-flows) receives the file even without a first skill and its package contains it. [Skill creation](skill.md#skill-adds-or-describes) fills a missing copy. [Provisioning](provisioning.md#standard-protection) protects differing copies.

<a id="plugin-sync"></a>
## Synchronise a plugin checkout

- status: observed
- realised: yes
- evidence: skills/_shared/scripts/verify/metadata.py; skills/setup/templates/sync/.plugins/plugin-manager/make.mk; skills/_shared/scripts/verify/common.py

The [plugin Make targets](plugin.md#delivered-copies) call `metadata.py sync` and `metadata.py check`. The current tool validates the portable `plugin.json` and derives `.claude-plugin/plugin.json`, including a display name when supplied. Check reports missing or differing metadata as `METADATA_STALE` without rewriting it. Sync writes changed output. Neither command installs or publishes.

The [local package builder](marketplace.md#local-packages) also uses plugin metadata. Marketplace catalogs have a [separate generator](marketplace.md#catalog-sync). Failures use the shared [message renderer](messages.md#texts-in-catalogues).

## Embedded Python runtime

The runtime belongs to the plugin containing it. The launcher in `skills/_plugins/plugin-manager/run.py` loads the adjacent regular `plugin_manager` package and injects one frozen `context` into a trusted script in the same interpreter. Path checks do not isolate script execution. Target validation belongs to the caller. Optional resources are checked by consumers only when needed. The caller supplies language tags and the message renderer handles fallback.

[Usage](../../../BUNDLE.md) and the [quick start](../../../README.md) show how to use the checkout without installation. Before `script`, use `--language`, `--help` and `--json` for launcher options. Script output remains independent. Exit codes are 0 for success, 1 for failure and 2 for invalid invocation. Only script execution is available. There is no root launcher, automatic distribution, package installation or change to [legacy delivery](#module-rules). The marker's 0.0.0 version and zero digest are placeholders. Validation checks syntax only. Checksum computation and release confirmation remain outside this capability.

<a id="runtime-public-access"></a>
### Start consumer scripts through the bundle

- status: approved
- realised: yes
- interface: skills/_plugins/plugin-manager/run.py script <plugin-relative-path> [arguments] and plugin_manager/__init__.py.
- measure: Launch two valid scripts at different depths from an unrelated working directory under Python 3.10+ with only the standard library. Both import Paths and Context from plugin_manager without editing sys.path and receive their arguments. An unrelated messages module cannot replace a bundle dependency. Reject a path outside the plugin, including a symlink escape, before execution. No launcher is required at the consumer root.

<a id="runtime-local-context"></a>
### Locate the owning plugin dynamically

- status: approved
- realised: yes
- interface: Paths.resolve(__file__) and Context.resolve() in isolated plugin copies with distinct names.
- measure: Exercise plugin.json, .claude-plugin/plugin.json and .codex-plugin/plugin.json individually and together. At the nearest manifest location use that order. Reject a malformed preferred manifest or a mismatched bundle without falling through to an enclosing checkout. Each copy resolves its own resources without a fixed parent count, a provider installation, a cache search, Git or required environment variables.

<a id="runtime-path-boundaries"></a>
### Resolve optional paths without requiring their contents

- status: approved
- realised: yes
- interface: Public immutable Paths with plugin_root, bundle_root, manifest, skills, shared, messages and provisioning.
- measure: Check each path against the consumer layout. A valid minimal plugin loads without skills/_shared, skills/_shared/messages, skills/_provisioning or a target repository. Resolution creates none of these. Missing required plugin identity, skills directory or bundle ownership fails in a controlled way.

<a id="runtime-immutable-context"></a>
### Share one immutable context per invocation

- status: approved
- realised: yes
- interface: Context.resolve(language=...) and Context.from_root(plugin_root, language=...) expose only paths, plugin_name and optional language.
- measure: Compare automatic and explicit construction for the same plugin. Both validate the root and identity. Reject an invalid explicit root. Attempts to mutate Context or Paths fail. Consecutive calls with different roots and languages, including an omitted language, do not affect earlier contexts. No target, module instances, approval or output state are stored in the context.

<a id="runtime-metadata"></a>
### Identify the bundle independently of its host

- status: approved
- realised: yes
- interface: bundle.json at the bundle root, schema 1 with name, version and checksum.
- measure: A schema-1 example with name plugin-manager, a MAJOR.MINOR.PATCH version and sha256 digest is readable. Missing required data and an unsupported schema produce a controlled failure. Reading metadata changes no file.

<a id="runtime-transition"></a>
### Keep legacy users operational

- status: approved
- realised: yes
- interface: Existing ensure/ensure.py and messages/base.py consumers, including the separately copied tools.
- measure: Compare current and updated entry points on the same isolated fixtures. A preview still leaves the target unchanged, old imports resolve and existing delivered tools run without requiring an unshipped context file.

### Runtime evidence and limits

The interfaces above map to `plugin_manager/__init__.py`, `paths.py` and `context.py` beside the launcher. [Integration tests](../../../tests/integration/plugin/test_bundle.py) run [consumer scripts](../../../tests/fixtures/bundle/consumer.py) in [isolated copies](../../../tests/support/bundle.py). They cover the six measures above, including the direct and launched ensure previews and a separately copied metadata tool. [Entry checks](../../../tests/contracts/test_context_resolution.py) and [delivery checks](../../../tests/contracts/test_ensure_delivery.py) distinguish local sources from shipped copies.

The reviewed implementation passed all eight integration cases and the full repository gate on Python 3.15.0 on 2026-12-18 (run test-697d955649764ad888735f99b53b3a5c). Ruff excludes skills/_plugins by default, so lint and format were also checked explicitly on the four new Python files. Python 3.10 execution and installed host behaviour were not tested.

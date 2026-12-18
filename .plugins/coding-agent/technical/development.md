# Repository development references

Development is managed through Coding Agent. These references support the product scopes without defining another product target.

- [Makefile](../../../Makefile) provides help, scaffold, quality-fix, install-hooks and sync-templates. It includes the plugin Make fragments. [Ruff settings](../../../pyproject.toml) target Python 3.10 and line length 100.
- [Coding Agent](../make.mk) delegates test and check to its engine. The configured engine supplies lint, format checks and tests. The [Plugin Manager fragment](../../plugin-manager/make.mk) also checks metadata on make check and supplies make verify for structure and documentation. These commands have different scopes.
- [Test organization](../../../tests/README.md) documents make test and make test case=<id>. The default selection includes unit, integration and contracts. It excludes external and model runs. Fixtures and support hold data and helpers. [Working rules](../../../AGENTS.md) govern approval and list the project checks.
- [Sandbox notes](history/2026-12-18/tests.md#sandbox-cause-fixed) explain the engine's .runs/ and TMPDIR constraints. [ensure_copy](../../../tests/support/ensure_copy.py) isolates the copied skills from the target's ancestors, [make_binary](../../../tests/support/make_binary.py) avoids the macOS shim's cache where possible, and [manifest_scope](../../../tests/support/manifest_scope.py) hides parent manifests in a message test. These are test accommodations. They add no product path rule.

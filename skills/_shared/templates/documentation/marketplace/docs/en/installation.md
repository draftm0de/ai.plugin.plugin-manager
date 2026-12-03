# ⚡ Installation

[Deutsch](../de/installation.md) | **English**

[Home](../../README.en.md) · [Installation](installation.md) · [Concepts](concepts.md) · [Development](development.md)

Here you add the marketplace. That installs no plugin yet: it only gives you the possibility to install the plugins of this marketplace. Which ones they are is listed on the [start page](../../README.en.md). Account access, repository permissions and your organisation's policies apply. Menu labels are those of the app and may differ.

## Claude

### Claude Desktop App

1. Open **Einstellungen**.
2. Scroll to **Anpassungen** and select **Plugins**.
3. Select **+ Hinzufügen → Marketplace hinzufügen**, then **Aus einem Repository hinzufügen**.
4. Enter `{{MARKETPLACE_URL}}` and select **Synchronisieren**.

The `/plugin` commands in the desktop app only open the plugin settings. Use this path.

### Claude CLI

In a terminal session started with `claude`:

```text
/plugin marketplace add {{MARKETPLACE_URL}}
```

## Codex

### ChatGPT Desktop App

1. Open the **user icon** and select **Settings**.
2. Select **Integration → Plugins**.
3. Select **+ Add → A Marketplace** and enter `{{MARKETPLACE_URL}}`.

### Codex CLI

```sh
codex plugin marketplace add {{MARKETPLACE_URL}}
```

### ChatGPT Workspace

As a workspace administrator:

1. Open **Admin → Plugins**.
2. Select **Add → Import marketplace**.
3. Enter `{{MARKETPLACE_URL}}` as the repository URL.
4. Leave **Path** and **Branch/Tag/Commit** empty to use the repository root on the default branch.
5. Start the import and review the result.

This admin path does not imply identical menus in every ChatGPT interface. No plugin ZIP is required.

## Update

Claude (terminal):

```sh
claude plugin marketplace update {{MARKETPLACE_NAME}}
```

Codex:

```sh
codex plugin marketplace upgrade {{MARKETPLACE_NAME}}
```

In the desktop apps you update in the plugin settings. Open a new chat afterwards.

## Remove

Claude (terminal):

```sh
claude plugin marketplace remove {{MARKETPLACE_NAME}}
```

Codex:

```sh
codex plugin marketplace remove {{MARKETPLACE_NAME}}
```

In the desktop apps you remove the marketplace in the plugin settings.

<hr>

This page is created automatically by `/plugin-manager:docs` (in Codex: `$plugin-manager:docs`). Do not edit it by hand.

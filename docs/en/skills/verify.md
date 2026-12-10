# 🛠 :verify

[Deutsch](../../de/skills/verify.md) | **English**

[Home](../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md) · [Development](../development.md) · [Shared files](../files.md)

## Description

`verify` tells you whether your repository follows the rules. It detects by itself whether it is a plugin or a marketplace and checks structure and documentation. It needs no setup with `setup`. It only reads: it changes nothing and runs no code of your repository.

## Workflow

1. Detects plugin or marketplace itself.
2. Checks the structure, the documentation and, where a plugin keeps files in sync, the hash files.

### What the report says

| Term | What does it mean? |
| --- | --- |
| Structure valid | Manifests, catalogs, skills and folders follow the rules. It says nothing about whether your skill does the right thing. |
| Local mapping incomplete | This machine lacks the path to the marketplace or the plugins. Normal after a fresh clone; needed for a local installation. |
| Documentation warnings | Missing pages, headings or links. They fail nothing. |
| Not checked | Whether Claude or Codex load the plugin and how the skill behaves there. |

## Example

`/plugin-manager:verify` (Codex: `$plugin-manager:verify`) before publishing.

## Reads and writes

Reads the repository. Writes nothing and runs no code of the repository. The CI of a repository set up with `setup` also checks the shared standards.

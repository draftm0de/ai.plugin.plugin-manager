# 🛠 :modify

[Deutsch](../../de/skills/modify.md) | **English**

[Home](../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md) · [Development](../development.md) · [Shared files](../files.md)

## Description

With `modify` you change what your repository says about itself: the technical name, the display name and the description. A marketplace has no description. First you see which files would change, including the marketplace entry. Nothing is written before your yes. The name and address of the repository stay, and `modify` does not rewrite the documentation.

## Workflow

1. Asks what should change. The repository need not be set up with `setup`.
2. For a plugin with a marketplace it asks for its folder, so that the entry there changes too.
3. Shows every affected file without writing.
4. Writes only after your yes.
5. Names the next steps: refresh the documentation with `docs`, commit and push the changes yourself.

### Questions from the workflow

| Question | What is it? | Mind |
| --- | --- | --- |
| What should change? | Technical name, display name or description | A marketplace has no description. |
| New value for "`<field>`" (currently: `<value>`)? | The new name or text | A new technical name changes the call forms and the installation. |
| Which marketplace does the plugin belong to? | The folder of your marketplace on this machine | Without it you change the entry there yourself. |
| May I write? | Above it stands the list of the files that change, also in the marketplace | On "No" everything stays as it is. |

## Example

"Give the plugin the display name Interview Coach."

## Reads and writes

Reads `plugin.json` or `marketplace.json` and the associated marketplace. Writes the manifests and, for a plugin, its marketplace entry if the marketplace folder is available on your machine. When you rename a marketplace, the affected plugins are only listed, not changed.

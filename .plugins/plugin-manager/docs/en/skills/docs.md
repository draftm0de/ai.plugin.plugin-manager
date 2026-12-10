# 🛠 :docs

[Deutsch](../../de/skills/docs.md) | **English**

[Home](../../../../../README.en.md) · [Installation](../installation.md) · [Skills](../skills.md) · [Concepts](../concepts.md)

## Description

`docs` takes care of how your documentation is built. It creates some of the pages itself; for the others you write the texts and only the structure matters. It creates missing pages. What does not fit is reported to you.

Which pages these are and what is checked depends on whether your repository is a plugin or a marketplace. `docs` detects that itself.

### Plugins

#### Created automatically

| File | Where the content comes from |
| --- | --- |
| `.plugins/plugin-manager/docs/<lang>/installation.md` | fixed text, plus the name of your plugin from `plugin.json` and the name and address of your marketplace |
| `.plugins/plugin-manager/docs/<lang>/skills.md` | fixed text, plus for each skill the section "Description" of its skill page |
| `.plugins/plugin-manager/docs/<lang>/concepts.md` | fixed text |

#### Written by you

Only the headings are prescribed. Everything below them is free.

**`README.md`** (and `README.<lang>.md` for each further language)

```text
# <title>                  required, exactly one
│   introduction           free
├── ## ⚡ Quick start       required
│   └── ### …              free
└── ## 🛠 Features          required
    └── ### :<skill>       required, one per skill
            explanation    at most 200 characters
            link           to .plugins/plugin-manager/docs/<lang>/skills/<skill>.md
```

**`.plugins/plugin-manager/docs/<lang>/skills/<skill>.md`** (one file per skill, file name equals skill name)

```text
# <title>                  required, exactly one
├── ## Description         required
│   └── ### …              free
├── ## Workflow            required
├── ## Example             required
└── ## Reads and writes    required
```

The `##` headings must have exactly these names and this order. In the README an icon may precede them. From "Description", `skills.md` shows only the text up to the first sub-heading.

#### Checked

- All pages exist, and the created pages have exactly their headings.
- The README has Quick start and Features, with exactly one entry per skill, short enough and linked.
- `skills.md` has one entry per skill, and every skill page has its four sections.

### Marketplaces

#### Created automatically

| File | Where the content comes from |
| --- | --- |
| `.plugins/plugin-manager/docs/<lang>/installation.md` | fixed text, plus the name and address of the marketplace; only add, update, remove |
| `.plugins/plugin-manager/docs/<lang>/concepts.md` | fixed text, the same as in plugins |

There is no page per plugin and no plugin list.

#### Written by you

Only the headings are prescribed. Everything below them is free.

**`README.md`** (and `README.<lang>.md` for each further language)

```text
# <title>                  required, exactly one
│   introduction           free, no quick start
└── ## 📦 Plugins          required
    └── ### <display name> required, one per plugin in marketplace.json
            explanation    free
            link           to the README in the repository of the plugin
```

An icon may precede `## Plugins`.

#### Checked

- All pages exist, and the created pages have exactly their headings.
- The README has exactly one entry per listed plugin, each with a link into its repository.
- Former pages `plugins.md`, `files.md` or `skills.md` are reported but not deleted.

### For both

`/plugin-manager:docs` writes the created pages anew on every run. Do not edit them by hand, your changes would be lost; each carries a note saying so at the bottom. Your own pages are only created when they are missing and are never overwritten.

If a file lies where `docs` wants to write one of these pages, and `docs` did not create it, it asks whether to delete it. On no it changes nothing.

When a fact is missing, for example the address of the marketplace, the page says "(not set yet)" and the command reports it.

`/plugin-manager:verify`, `make verify` and CI also check that every language is linked and no internal link leads nowhere. Everything they find is a **warning**: CI stays green. Whether and how you write your documentation is your decision.

`<lang>` stands for each selected documentation language.

## Workflow

1. The first time, clarifies the documentation languages. The repository need not be set up with `setup`.
   For a plugin that does not know its marketplace yet, it also asks for its folder and enters name and address in `plugin.json`.
2. Writes the automatically created pages anew and creates missing pages.
3. Checks structure and links.
4. Reports briefly what was written and what is still open. It writes no texts.

You are asked only the first time: for the documentation languages ("Which documentation languages?") and, for a plugin, for the marketplace ("Which marketplace does the plugin belong to?").

## Example

`/plugin-manager:docs` (Codex: `$plugin-manager:docs`) after adding a skill: the skills page gets its section.

## Reads and writes

Reads the facts of your repository, for example `plugin.json`, without running code. Writes the README and pages under `.plugins/plugin-manager/docs/`; it does not change your existing texts. When you name a marketplace, it reads name and address there and writes both into `plugin.json` under `extensions` → `io.draftmode.marketplace`.

# Repository language policy

## Selection and layout

Documentation languages are a repository decision, not a plugin-wide bilingual requirement. Before creating docs, honor the user's choice or read `.plugins/plugin-manager/docs/documentation.json`. If neither determines the languages, ask once. Store only the settings under `documentation`, for example:

```json
{"languages": ["en"], "default_language": "en"}
```

English only: `README.md` and `.plugins/plugin-manager/docs/en/`. German only: `README.md` and `.plugins/plugin-manager/docs/de/`. Bilingual: the chosen default owns `README.md`; the other uses `README.de.md` or `README.en.md`. All guides keep their names under `.plugins/plugin-manager/docs/<language>/`. Counterpart links are required only with both languages. No language switch or missing-language warning for intentionally monolingual repositories.

Existing manifests require explicit documentation.languages and documentation.default_language. Missing policy is an error; existing pages never supply implicit defaults. New projects require explicit language selection. Preserve existing files; no automatic migration.

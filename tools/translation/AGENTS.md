# Mind-Fu Translation project instructions

This directory maintains the Word translation workflow for cervisianism.org. Run translation commands from this directory. Website sources and site builds live at the repository root.

## Working rules

- Never edit an English source document in place.
- Put versioned English `.docx` files in `input/`.
- Generate translations into `output/`.
- Treat `config/glossary.csv` and `config/style-guide.md` as editorial source files.
- Preserve existing user documents and translation memories in `jobs/`.
- Keep manuscript inputs, jobs, generated translations, and QA reports local. Use the generated sample for repository tests.
- Before changing translation behavior, add or update a regression fixture in `tests/`.
- After changing code, run the fixture preparation, build, structural validation, and Python compilation checks.
- After generating a real translated `.docx`, render and visually inspect every page whenever the document tools are available.
- Record user-visible workflow changes in `CHANGELOG.md` and update `VERSION` according to semantic versioning.

## Versioning

- PATCH: bug fix with unchanged workflow and file formats.
- MINOR: backward-compatible capability such as a new language or QA check.
- MAJOR: incompatible segment schema, command, directory, or memory format change.

## Scope

Translation and Word reconstruction live here. Future document splitting and reassembly should be implemented as a separate module with its own tests, while sharing the glossary and style configuration.

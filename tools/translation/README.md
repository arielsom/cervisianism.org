# Mind-Fu translation workflow

This workspace keeps the English Word document as the source of truth and produces one Word file per language. It is designed for repeated releases (`v0.2`, `v0.3`, and later) while preserving Word formatting as far as Word's run structure allows.

Run the commands below from `tools/translation/` in your checkout of this repository. The workflow operates on Word documents independently of the website's Markdown publishing commands.

## What is preserved

- page setup, sections, styles, numbering, tables, images, links, headers, footers, footnotes, and endnotes;
- bold, italic, color, and other character formatting attached to each Word run;
- the original English file, which is never edited in place.

Translation can change line wrapping and page breaks. Visual review remains mandatory for each generated language.

## Folder layout

```text
config/       multilingual glossary, language settings, style guide
input/        place the current English .docx here
jobs/         extracted segments and reusable translation memory
output/       generated French and Spanish .docx files
scripts/      translation and Word round-trip logic
qa/           rendered pages and QA reports (generated)
```

## First use

1. Copy the English document into `input/`.
2. Review `config/glossary.csv` and `config/style-guide.md`.
3. In PowerShell, from this folder, run:

```powershell
./translate.ps1 -Source ./input/Mind-Fu-v0.2.docx
```

By default the automatic mode uses the OpenAI Responses API and the model configured in `config/languages.json`. Set `OPENAI_API_KEY` in the environment before running it. The script sends only extracted textual segments, the glossary, and the style guide; images and the Word package itself remain local.

Generated files appear in `output/`, with a job directory in `jobs/` that can be retained as translation memory for later versions.

Each build also writes a machine-readable report in `qa/`. Warnings flag possibly untranslated paragraphs and violations of locked glossary terms; missing or stale translations stop the build.

## Codex / human review mode (no API key)

Prepare editable translation files:

```powershell
./translate.ps1 -Source ./input/Mind-Fu-v0.2.docx -PrepareOnly
```

This creates `jobs/Mind-Fu-v0.2/targets.fr.json` and `targets.es.json`. Translate each `text` value without changing segment IDs or span indexes, then build:

```powershell
./translate.ps1 -Source ./input/Mind-Fu-v0.2.docx -BuildOnly
```

These JSON files are also the clean hand-off point for a Codex task: ask Codex to translate the blank targets using the glossary and style guide, then run the build and visual QA.

## Repeated versions

- Give each English source a versioned filename.
- Keep old job folders. When the same segment text reappears, the local translation memory is reused.
- Update the glossary before translation, not afterward.
- If a glossary decision changes, remove the affected target entries or use `-Force` to regenerate them.
- Review the QA report and every rendered page before publishing.

For final visual QA, open both generated documents in Word or ask Codex to render every page and inspect it. The build validates the Word package and its segment coverage, but only a page render can reveal language-dependent wrapping or page-break changes.

## Useful commands

```powershell
# French only
./translate.ps1 -Source ./input/Mind-Fu-v0.3.docx -Languages fr

# Re-translate instead of using cached targets
./translate.ps1 -Source ./input/Mind-Fu-v0.3.docx -Force

# Direct Python interface
python ./scripts/mindfu_translate.py run --source ./input/Mind-Fu-v0.3.docx --languages fr es
```

## Editorial policy

The glossary has priority over fluent alternatives. Entries marked `locked` must be used exactly; `preferred` entries should be used unless grammar requires an inflection. Add conceptual notes in English so they guide every language consistently.

The workflow deliberately does not split or reassemble the book into chapters. That is the separate second phase of the Mind-Fu publishing system.

## Maintaining the workflow

- `VERSION` identifies the workflow release.
- `CHANGELOG.md` records user-visible changes.
- `AGENTS.md` gives future Codex tasks the project rules and test requirements.
- Git tracks the engine, configuration, documentation, and sample fixture sources. Manuscript inputs, generated Word files, QA reports, and translation memories are ignored.
- To reuse earlier translations, copy your local `jobs/` directory from the previous workspace into this directory. The job files and language memories remain reusable here.

## Test the workflow without an API key

The translation commands use Python's standard library. The sample generator and validator also need `python-docx`.

```powershell
python -m pip install -r requirements-test.txt
python scripts/create_fixture.py
python scripts/mindfu_translate.py prepare --source input/Mind-Fu-workflow-sample.docx --languages fr es
python tests/apply_sample_targets.py
python scripts/mindfu_translate.py build-all --source input/Mind-Fu-workflow-sample.docx --languages fr es
python tests/validate_fixture.py
python -m compileall -q scripts tests
```

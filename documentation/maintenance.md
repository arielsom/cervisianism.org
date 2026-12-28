# Maintenance and troubleshooting

## Python publisher

`publish.py` resolves its repository root from its own location. `pandoc()` invokes the external executable with UTF-8 input/output and raises on failure. `assemble()` parses each source into Pandoc JSON, walks top-level blocks, shifts headings and recursively expands standalone include paragraphs. A Pandoc document has metadata and a list of blocks; a Header contains level, attributes and inline content; a Div contains attributes and nested blocks. Included metadata is not merged. The parser disables smart punctuation, automatic heading identifiers, YAML metadata blocks and implicit figures. Use literal typographic dashes where consistency matters.

`render()` converts the assembled JSON to HTML or another format. `discover_pages()` finds language-suffixed sources using the `LANGUAGES` dictionary. `add_parent_pages()` adds implicit ancestors. `website()` first renders content and collects titles, then builds navigation and substitutes `$lang`, `$title`, `$breadcrumbs`, `$content`, `$children`, `$language_switch` into `templates/page.html` using Python's `string.Template`. Escape authored titles and URLs when generating HTML. Copy static files after page generation. There is no output cleanup: delete obsolete generated files deliberately, preserving PDFs and other intended assets.

`document` assembles one source and passes JSON to Pandoc with the requested output filename. PDF and TEX outputs receive the PDF filter/header and layout options. The localized configuration derives language from the source stem (`README.fr.md` -> `fr`) and passes `-M lang=fr`. Keep language metadata distinct from `-V` template variables: Lua needs metadata. Use a language-suffixed source. PDF defaults are XeLaTeX, A4, 25 mm margins, 11 pt, line spacing 1.1. Override the engine with `--pdf-engine` only if necessary.

## Lua for a Python maintainer

Lua tables are both maps (`labels.technique`) and sequences (`{a, b}`). `local` limits scope; functions end with `end`; `nil` means absent; `..` concatenates strings; `ipairs` iterates a sequence starting at 1. `--` starts a comment. A literal backslash in a quoted Lua string is `\\`. Pandoc supplies the `pandoc` global and AST constructors. This script runs inside Pandoc, not as a standalone Lua program.

`filters/pdf.lua` uses `latex()` to create raw LaTeX blocks and `latex_title()` to render heading inlines safely through Pandoc's LaTeX writer. The latter removes trailing whitespace. Do not concatenate unescaped arbitrary Markdown text into TeX commands.

The localized filter uses three explicit passes, returned at the end of the file:

```lua
return {
    { Meta = Meta },
    { Div = Div },
    { Header = Header }
}
```

`Meta` reads the required `publication-labels` metadata supplied by Python from `localization.json`. Missing labels are errors. Explicit pass ordering ensures labels are loaded before Div processing. Native Pandoc language metadata is separate. `Div` recognizes `.table-of-contents`, `.demonstration`, and included `.techniques`/`.exercises`. Other Divs remain unchanged. The TOC marker becomes `\\clearpage` and `\\tableofcontents` in Lua source. Technology blocks become raw begin/end commands around their existing content. The first heading provides the continuation title; it remains in the content so it can appear in the TOC. Adjacent paragraphs receive extra vertical space. `Header` turns H1 into a centered title and inserts a page break before H2. H3-H5 are rendered normally by Pandoc. Returning nil leaves an element unchanged; returning a list replaces it with those blocks.

The interface between Lua and TeX is a three-argument environment in the localized version:

```latex
\begin{technologybox}{TECHNIQUE}{Essuyage}{suite}
... content ...
\end{technologybox}
```

All three arguments must agree with the template definition. The original English-only version had two arguments; do not mix versions of these files.

## LaTeX for a Python maintainer

Pandoc generates a complete LaTeX document. `templates/pdf-header.tex` is an additional preamble, not a full template. XeLaTeX compiles the generated document. TeX commands start with a backslash, required arguments use braces, optional arguments use square brackets, `%` starts a comment. `\begin{...}` and `\end{...}` delimit environments. In a macro definition, `#1`, `#2`, `#3` refer to its arguments.

The header loads `tcolorbox` and its `breakable` library for shaded boxes, and `titlesec` for heading styles. `\AtBeginDocument{\setcounter{tocdepth}{3}}` includes headings through Markdown H3 with the current Pandoc article heading mapping. H4 maps to `\paragraph`, H5 to `\subparagraph`; titlesec makes these block headings rather than run-in headings. H5 is bold italic. `\titlespacing*` controls indentation and before/after spacing. `\newtcolorbox{technologybox}[3]{...}` defines the box; `title={#1}` is the category label, `title after break={#2 -- #3}` is the localized continuation heading. Colors use gray percentages; dimensions use pt or mm. `breakable` permits page splits. The box uses ragged-right text and paragraph spacing. Change visual styling here, not in application sources. `lang` allows Pandoc/TeX to select localized TOC text and hyphenation. Exact TeX language package selection depends on Pandoc version and engine.

## Translation script

`translations.py` discovers language suffixes using a regular expression, including languages beyond those published on the website. It hashes UTF-8 text with SHA-256 after universal newline normalization. Windows CRLF and Unix LF therefore compare equally. Other textual changes, even punctuation or whitespace, change the hash. The version-1 JSON registry maps content IDs to language/hash pairs. `sync` records all existing versions of one ID, requires at least two versions and writes via a temporary file and replacement. It does not translate, compare meaning, or commit Git changes. `status --languages en fr` reports missing, modified, new, removed or unreviewed versions. Without `--languages`, expected languages are en/fr/es. Exit codes: 0 clean/success, 1 pending status, 2 error. `--root` before the subcommand permits testing against a separate repository tree.

If sync says at least two versions are required, check the ID and filenames. For a README use its directory ID; for the homepage use `.`. Do not blindly sync every file to clear warnings. Review differences with Git and read the assembled text. Commit registry and reviewed sources together. The glossary's Required/locked terms are mandatory; Preferred terms allow contextual choices. Historical style-guide references to Mind-Fu are retained terminology, not a requirement to rebrand current content.

## Diagnostic workflow

1. Confirm repository root, source path, UTF-8 encoding and executable availability. On Windows reopen the terminal after installing software.
2. Generate assembled Markdown (`document ... preview/test.md`). If content or heading hierarchy is wrong, investigate sources/includes and Python assembly, not TeX.
3. Generate `preview/test.tex` using the same source. Inspect `technologybox` arguments, language setup, headings and TOC commands. If Lua fails, read the reported line; check matching `end`, quotes, commas, concatenation and the final filter table. If TeX generation works but PDF fails, the problem is likely downstream in TeX or its packages.
4. For TeX diagnostics, run `xelatex -interaction=nonstopmode -halt-on-error test.tex` from the preview directory. Inspect the first real error in `test.log`; missing `.sty` files usually mean missing packages. Run again as needed to resolve TOC references. This manual run is diagnostic, not the canonical publication command. Pandoc may use temporary directories for normal PDF builds.
5. If PDF works but styling is wrong, isolate a small source reproducing the issue. Check both English and French after changing shared formatting. Check title, TOC, all category boxes, continuation titles, troubleshooting headings, page breaks, accents and final page. A small number of sparse pages is acceptable; do not add fragile per-page hacks.
6. For HTML, preview using a local HTTP server rather than opening file URLs (absolute links need a site root). Check breadcrumbs, child lists, language switches, crest/static assets and stale pages. Review `git status` before pushing. If publication is missing, confirm the real build targeted `docs/`, not `preview/`.

Slow builds: every parse/render invokes Pandoc; the same asset may be parsed independently for its page and for an application. Managed PCs have exhibited roughly three seconds per invocation, versus much faster warm runs on a personal PC. The cause was not established. Batch edits before building. Do not add caching unless measured cost warrants invalidation complexity.

## Extending the system

New technology: add a language-suffixed file in the appropriate category, follow its heading convention, include it explicitly in applications where useful, and review translations. New application: create a directory with README language versions; assemble and publish as above. No manifest registration needed. New language: add a complete entry to `localization.json`, verify TeX language support and update the static root language selection if desired, extend glossary/style guidance, and review the independent expected translation language set in `translations.py`. Do not translate IDs. Verify website navigation and PDF independently.

## Release checklist and documentation baseline

Review source changes and translation status; assemble affected applications; generate both PDFs after shared changes; review representative pages and all expected sections; regenerate website; inspect preview and actual output; remove obsolete files deliberately; commit and push. Use Git history to recover previous sources and code, not generated files as editorial originals.

Update this guide alongside architectural changes; record why, not merely what changed.

## Publication localization

Generated publication labels are centralized in
`localization.json` at the repository root.

This file defines supported publication languages,
language display names, automatic navigation titles,
and PDF-specific labels.

Python selects the language and passes PDF labels to
the Lua filter through Pandoc metadata. Lua handles
structural transformations without selecting languages.
LaTeX handles visual presentation.

Explicit Markdown titles take precedence over generated
navigation titles. Unknown directory names fall back
to automatic title generation.

Publication localization is independent of editorial
translation and Pandoc's native language handling.

## Publishing downloadable PDFs

Generate PDFs in their definitive publication directories
before generating the website.

When previewing, copy the PDFs into the corresponding
preview directories before running the website command.

The website publisher checks for PDF existence in the
destination directory, not in the source directory.

The download label is defined in localization.json,
under website.download_pdf for each language.

The publisher does not check whether an existing PDF
is up to date with its Markdown sources. Regenerating
outdated PDFs remains the maintainer's responsibility.

The link appears after the first H1 (or before the body if there is no H1). The server filename is the stable content slug; the suggested download filename uses the localized page title. Language switches appear above breadcrumbs and content.

## Regression tests

From the repository root, run `python -m unittest discover -s tests -v`. Tests use temporary fixtures rather than modifying published content. Pandoc-dependent tests are skipped if Pandoc is unavailable; install it for a complete run. TeX generation tests do not require compiling a PDF. Continue to review actual PDFs after shared formatting changes.

## Known working toolchain

Baseline recorded 2026-12-28 on Windows:

- Python 3.14.0
- Pandoc 3.15 (embedded Lua 5.4)
- MiKTeX 26.5, MiKTeX-XeTeX 4.18

All ten regression tests passed in 4.336 seconds with Python and Pandoc above. XeLaTeX availability was confirmed separately; PDF compilation was not part of this test run. These versions are reference versions, not strict pins. After toolchain installation or PATH changes, restart PowerShell before checking executable availability.

Use `python --version`, `pandoc --version`, and `xelatex --version` to record subsequent validated environments.

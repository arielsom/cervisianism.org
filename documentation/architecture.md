# Architecture and design decisions

## Purpose and constraints

The project is not a book-production business or a publishing platform. The first book, *Relieve Stress-Related Pain*, is an application of mind technology; the longer-term aim is to develop useful technology, test it through applications and share what is learned. The book originally helped organize the thinking. Publication is a means, not the end. Keep the project open, inexpensive, religion-compatible and experimental. Avoid making explanatory models into doctrines. The future is deliberately not specified in detail.

There are two feedback loops: applications exercise and improve technology; developing the mind can also change capabilities and motivations, enabling constructive work including further technology development. The latter belongs to the wider Cervisianism project, not the publishing system.

## Source and output layout

```text
content/
  README.en.md / README.fr.md
  about-this-material.en.md / about-this-material.fr.md
  applications/relieve-stress-related-pain/README.en.md (and .fr.md)
  technology/
    techniques/
    exercises/
    models/
    methodology/
translation/
  glossary.md
  style-guide.md
  sync.json
publish.py
translations.py
localization.json
tests/
filters/pdf.lua
templates/page.html
templates/pdf-header.tex
assets/                       reusable original visual assets
static/
docs/                         published site and PDFs
preview/                      local disposable builds
```

The four technology categories distinguish how to achieve an effect (techniques), develop a capability (exercises), think about phenomena (models), and approach work (methodology). Practice-building belongs in methodology. Mind is a conceptual umbrella, not an extra directory or URL segment.

An application contains its own narrative, learning sequence, transitions and context. Shared technology lives separately. The first application includes nine techniques, five exercises, two models and two methodology assets. Do not extract every potentially reusable paragraph: actual reuse in a second application should drive further modularization. Readability takes precedence over eliminating duplication. Include a full asset when the reader needs it in context; link to it when a reference suffices. Avoid conditional assembly and a general-purpose templating language until a concrete need appears.

## Source conventions

Files are named `<stable-id>.<language>.md`, using lowercase hyphenated IDs. A directory entry page uses `README.en.md`, `README.fr.md`, etc. No language is the master. The ID is the relative path without language and extension, with README replaced by its parent directory. Root ID is `.`. Keep IDs stable across title changes and languages.

Each technique/exercise starts with an H1 title, followed by H2 Summary, Instructions, What to expect, Troubleshooting (localized). Individual troubleshooting problems are H3 headings, followed by response paragraphs. Retain an empty troubleshooting section with a dash. Models and methodology need not follow that structure. Preserve meaningful emphasis and lists. No mandatory YAML metadata or asset numbering.

Includes are standalone paragraphs, for example from the pain application:

```markdown
{{include:3 ../../technology/techniques/wiping.en.md}}
{{include:2 ../../technology/methodology/building-a-practice.en.md | Appendix — Building a Practice}}
```

The number specifies the included root heading level relative to the enclosing document base (absolute in the root document). Paths are relative to the file containing the directive. The optional title override changes the first heading of the included copy, not its source. The assembler shifts all headings, rejects levels above six and detects recursive inclusion. Include the matching language explicitly. There is no automatic language substitution. Included content is wrapped in a semantic Pandoc Div with classes `included` and the source parent directory name.

## Publication pipeline

```text
Markdown sources -> Pandoc JSON AST -> Python recursive assembly
                                      |-> Pandoc HTML -> page template -> docs/
                                      |-> Pandoc Markdown -> inspection
                                      |-> Lua filter -> LaTeX -> XeLaTeX -> PDF
```

Assembly is independent of output format. Pandoc handles parsing and rendering; Python handles composition and website organization. Lua is used only for PDF-specific structural transformations. LaTeX controls typography and box appearance. Do not implement a Markdown parser or duplicate the assembly logic in Lua.

## Website conventions

Language-first URLs, stable untranslated slugs, `index.html` in each directory. Example: `/fr/technology/techniques/wiping/`. Publish every discovered source in supported languages. Missing directory entry pages are generated automatically from folder names; a README supplies editorial content/title when needed. Immediate child links are generated alphabetically by title, breadcrumbs use actual ancestor titles, and language switches appear only where a counterpart exists. Applications are assembled as continuous pages; technology assets are also independently accessible.

Automatic navigation is the default, editorial navigation an exception. No separate manifest, manually maintained navigation tree, publication exclusion mechanism or custom sorting yet; footer membership is the only child-navigation exception. Original reusable visual assets belong in `assets/` and are not automatically published. Web-ready derivatives belong in `static/`. Static files are copied from `static/`; root language redirection lives there. The HTML template is intentionally minimal. Generated directory titles use localization.json, with a humanized slug fallback. Language switches precede breadcrumbs and content.

Common website context pages are ordinary multilingual content. The ordered `FOOTER_PAGES` tuple in `publish.py` defines their content IDs. Every generated page links to available same-language versions in a website-only footer, using their localized titles. Footer pages are excluded from automatic child navigation to avoid duplicate links. The footer is not part of assembly or PDF generation.

PDFs live beside their application HTML with the slug as filename. Versions are inside the document rather than in public filenames. Generate PDFs explicitly; a website build should not unexpectedly trigger expensive TeX builds. Download links are generated for existing PDFs.

## Translation design

Side-by-side language sources replace the earlier Word-based translation workflow. Preserve glossary and style guide; no Word translation engine or private translation memories are needed in the public repository. The sync registry tracks reviewed source revisions symmetrically. It cannot judge meaning or translation quality. Review all affected versions before recording a baseline. Included files are tracked separately; changing an asset does not change the application's own hash. Spanish terminology is retained for future migration, but website publication currently supports English and French.

## Historical acceptance and boundaries

The original v0.3 Word manuscript was modularized with the criterion that every textual difference in the reassembled English document be identifiable, explainable and intentional. The English comparison found category labels moved to rendering, standardized Instructions headings and removed heading colons; the manuscript then became Markdown-authoritative. Original Word/PDF files are historical references, not build inputs. French was migrated and reviewed subsequently. This does not imply pixel-perfect equivalence or scientific validation of the content.

Known tradeoffs: forced section page breaks can leave sparse pages; boxes can split; generated files can become stale; repeated Pandoc subprocesses can be slow on managed Windows PCs. These are accepted for now. Prefer a concrete failing use case before adding caches, build systems, metadata schemas or special-case layout logic.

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

## Downloadable publications

A PDF can accompany any non-homepage website content page.

The PDF must be located alongside the generated index.html
and its filename must match the final segment of the
content ID, followed by .pdf.

The website publisher detects the PDF and inserts a
localized download link immediately below the main title.

Download links are publication elements, not source
content. They are therefore absent from assembled
documents.

PDF generation remains independent of website generation.

The suggested download filename is derived from the
localized page title, independently of the stable
server filename.

## Mermaid diagrams

Fenced Mermaid blocks remain authoritative Markdown. After recursive assembly, the HTML and PDF/LaTeX publication paths recursively replace Mermaid CodeBlocks in the Pandoc AST, including those inside included Divs. Markdown and other output formats retain the source. Mermaid CLI is resolved only when a diagram is encountered. HTML uses SVG with responsive sizing; LaTeX uses high-resolution PNG to avoid a separate SVG conversion dependency. Generated images are publication outputs, stored beside each page or document in diagrams/ with source-hash filenames. They are regenerated on publication, not manually maintained. Errors identify the enclosing source and diagram hash. No translation registry changes are needed beyond ordinary localized source hashes.

### Static SVG assets

Source-relative Markdown SVG images are resolved before inclusion, copied by content hash into each website page's diagrams directory, and passed to Pandoc as absolute paths for PDF/LaTeX. PDF publication requires rsvg-convert. Native SVG text is recommended; HTML foreignObject labels are not supported by the tested converter. Translation synchronization tracks Markdown only, so localized SVG changes require explicit review. Mermaid PDF images use 65% text width.

# Cervisianism — repository guide

This repository publishes multilingual content for cervisianism.org as HTML and downloadable books. Markdown is the editable source; generated HTML and PDFs are publication outputs, not manuscripts. The project is an open-source exploration of developing the mind and its implications for the future. Keep the infrastructure small enough for one part-time maintainer.

Read [architecture](documentation/architecture.md) for the design and [maintenance](documentation/maintenance.md) for internals and recovery procedures.

## Setup

Clone the repository. Install Python 3, Pandoc and a TeX distribution providing XeLaTeX (MiKTeX on Windows has been used). The Python scripts use the standard library; no pip dependencies are required. Git and a text editor are sufficient for editing. Save sources as UTF-8. On Windows, Pandoc can be installed with `winget install --id JohnMacFarlane.Pandoc -e`. Restart PowerShell after installation if PATH has changed. MiKTeX may need to install packages on first use; check its console for updates and package errors.

From the repository root, check `python --version`, `pandoc --version`, `xelatex --version`. Record working versions when troubleshooting; exact dependency versions are not pinned.

## Optional Mermaid diagrams

Install a supported Node.js LTS release and npm, then run:

```powershell
npm install -g @mermaid-js/mermaid-cli
mmdc --version
```

Mermaid CLI uses Puppeteer/Chromium; allow its browser installation and check
the CLI installation instructions if the browser cannot start:
https://github.com/mermaid-js/mermaid-cli

Restart the shell if PATH changes. Mermaid CLI is only needed when publishing
HTML, PDF or LaTeX containing fenced `mermaid` blocks. Markdown assembly
preserves the blocks. Use an optional fenced attribute such as
`{.mermaid alt="Description of the diagram"}` for meaningful alternative text.

HTML uses responsive SVG images; PDF/LaTeX uses high-resolution PNG images
with a white background and neutral theme. Generated images live in a
`diagrams/` directory beside the publication, named by source hash.
Commit generated website images with HTML. Keep the PNG files beside
intermediate LaTeX output for recompilation on the same machine; PDF embeds
the images. Old generated images are not automatically removed.
Review diagrams on a narrow screen and in the PDF; complex diagrams may
need simplification. Labels are translated in localized Markdown sources.

## Optional static SVG diagrams

Store SVG files beside their Markdown source and reference them with ordinary
Markdown images, e.g. `![Diagram](figure.en.svg)`. Paths are relative to the
originating Markdown, including included assets. Use native SVG text rather
than HTML foreignObject labels for PDF compatibility. Website publication
copies SVGs into the page's diagrams directory; PDF publication requires
rsvg-convert on PATH and delegates conversion to Pandoc.

On Windows, install MSYS2 and, in its UCRT64 shell, update with
`pacman -Syu` (restart and repeat if prompted), then install
`pacman -S mingw-w64-ucrt-x86_64-librsvg`. Add the UCRT64 bin directory
to PATH (default C:\\msys64\\ucrt64\\bin) and check `rsvg-convert --version`.
No SVG converter is needed for website-only publication. Localize SVG labels
alongside Markdown and review asset changes explicitly: translation hashes
currently track Markdown, not SVG bytes.

## Everyday commands

All examples run from the repository root in PowerShell (also valid in most shells).

```powershell
python translations.py status --languages en fr
python publish.py website --output preview
python -m http.server 8000 --directory preview
```

Open http://localhost:8000/en/ or /fr/. Stop the server with Ctrl+C. Regenerate and refresh to see changes. `preview/` is disposable and should remain ignored by Git.

Build a readable assembled manuscript or intermediate LaTeX for debugging:

```powershell
python publish.py document content/applications/relieve-stress-related-pain/README.en.md preview/pain-assembled.md
python publish.py document content/applications/relieve-stress-related-pain/README.en.md preview/pain-assembled.tex
```

Publish the books explicitly:

```powershell
python publish.py document content/applications/relieve-stress-related-pain/README.en.md docs/en/applications/relieve-stress-related-pain/relieve-stress-related-pain.pdf
python publish.py document content/applications/relieve-stress-related-pain/README.fr.md docs/fr/applications/relieve-stress-related-pain/relieve-stress-related-pain.pdf
python publish.py website
```

Review generated outputs, check Git diff, commit sources, reviewed translation registry and intended publication outputs, then push. GitHub Pages serves `docs/` (check repository Pages settings if deployment fails). Website publication detects existing PDFs and generates localized download links. Website publication does not rebuild PDFs or remove obsolete pages.

## Editing and translating

Edit `content/`, not `docs/`. Consult `translation/glossary.md` and `translation/style-guide.md`. Edit whichever language is appropriate; review corresponding versions and record equivalence only after review:

```powershell
python translations.py sync technology/techniques/wiping
python translations.py sync applications/relieve-stress-related-pain
python translations.py sync "."
python translations.py status --languages en fr
```

The last sync example is the homepage. Do not include `README` or a language suffix in IDs. Sync records hashes, not translations. Rebuild affected applications after editing included assets, even if the application source itself did not change.

## Regression tests

Run `python -m unittest discover -s tests -v` before merging infrastructure changes. Install Pandoc for the full suite. See the maintenance guide for manual PDF checks.

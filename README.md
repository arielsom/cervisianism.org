# Cervisianism publisher v0.2

Single public repository. GitHub Pages serves main:/docs; all source and branches are public.

## Windows setup

Install Python 3 and Pandoc (https://pandoc.org/installing.html). Open a new PowerShell window in this folder and run `python --version` and `pandoc --version`. No pip packages are required. For PDF only, install a TeX distribution such as MiKTeX with XeLaTeX and ensure `xelatex` is on PATH.

## Build and preview

```powershell
python publish.py website
python -m http.server 8000 --directory docs
```

Open http://localhost:8000. Stop the server with Ctrl+C. Edit content/en.md and content/fr.md, then rebuild. The shared language links are in templates/page.html. Static infrastructure and audio are in static/.

## Publish

Clone arielsom/cervisianism.org using GitHub Desktop. Copy this package's contents into the clone root (not into a subfolder). Keep the existing root website files for the first commit. Build with `python publish.py website`, review, commit and push to main. In GitHub Settings > Pages, change the source to main /docs and save. Verify the live site and custom domain before removing the seven obsolete root website files in a second commit. Keep docs/CNAME. No DNS changes are needed.

Use a develop or feature branch for work in progress. Merge reviewed changes into main to publish. Only pages listed in publications/website.json and files in static/ are copied into docs. The publisher overwrites managed files but does not remove stale files; remove obsolete generated pages manually when retiring them. Commit docs along with source changes. output/ is ignored and intended for local document exports. Do not put confidential content in any public branch.

## Reusable content

Use an H1 as the root of each asset and H2/H3 for its descendants. Put `{{include: asset.md}}` in a paragraph by itself, with blank lines before and after. Paths are relative to the including file. The included H1 becomes one level below the current heading; sibling inclusions use the same parent. Recursive inclusions work; cycles and headings beyond H6 are rejected. Only top-level Markdown blocks are supported for inclusion and heading shifting. Asset-relative media links, cross-references, metadata merging and automatic page discovery are not implemented yet. Keep links valid in the final publication. Raw HTML is allowed for web-specific features such as downloads; it is not portable to PDF.

```powershell
python publish.py document examples/guide.md output/guide.html
python publish.py document examples/asset.md output/asset.pdf
python publish.py document examples/guide.md output/guide.pdf
```

The HTML document command produces a fragment; the website command applies the page template. PDF uses Pandoc defaults. Examples are not part of the public website.

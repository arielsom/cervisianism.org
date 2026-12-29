"""Local publisher. Requires Pandoc on PATH; PDF also requires a PDF engine."""
import argparse
import hashlib
import tempfile
import json
from pathlib import Path
import re
import shutil
from string import Template
import subprocess
from html import escape

ROOT = Path(__file__).resolve().parent
FOOTER_PAGES = ('about-this-material',)
READER = 'markdown-smart-auto_identifiers-yaml_metadata_block-implicit_figures'


def pandoc(args, data):
    """Run Pandoc with UTF-8 input and return stdout. Raise on nonzero exit."""
    return subprocess.run(['pandoc', *args], input=data, encoding='utf-8',
                          stdout=subprocess.PIPE, check=True).stdout



def assemble(path, base=1, stack=()):
    """Recursively expand standalone includes into a Pandoc JSON document.

    Args:
        path: Source Markdown path.
        base: Output heading level corresponding to source H1.
        stack: Resolved ancestor paths for cycle detection.

    Returns:
        Document AST with included blocks wrapped in semantic Divs.
        Included metadata is not merged.

    Raises:
        ValueError: Cycle, malformed include, invalid title override or heading overflow."""
    path = path.resolve()

    if path in stack:
        raise ValueError(f'Circular inclusion: {path}')

    doc = json.loads(pandoc(
        ['-f', READER, '-t', 'json'],
        path.read_text(encoding='utf-8')
    ))

    def resolve_svg(node):
        """Resolve local SVG references before expanding nested includes."""
        if isinstance(node, list):
            return [resolve_svg(item) for item in node]
        if not isinstance(node, dict):
            return node
        if node.get('t') == 'Image':
            target = node['c'][2]
            url = target[0]
            if url.lower().endswith('.svg') and not url.startswith('/') and not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', url):
                asset = (path.parent / url).resolve()
                if not asset.is_file():
                    raise ValueError(f'{path}: missing SVG asset {url}')
                target[0] = asset.as_uri()
        return {key: resolve_svg(value) for key, value in node.items()}

    doc = resolve_svg(doc)
    blocks = []

    for block in doc['blocks']:
        if block['t'] == 'Header':
            level = block['c'][0] + base - 1

            if level > 6:
                raise ValueError(f'Heading exceeds level 6: {path}')

            block['c'][0] = level

        if block['t'] == 'Para':
            inline = block['c']

            if all(x['t'] in ('Str', 'Space') for x in inline):
                text = ''.join(
                    x['c'] if x['t'] == 'Str' else ' '
                    for x in inline
                )

                if text.startswith('{{include:'):
                    
                    match = re.fullmatch(
                        r'\{\{include:([1-6]) (.+)\}\}', text
                    )

                    if not match:
                        raise ValueError(
                            f'Invalid inclusion in {path}: {text}'
                        )

                    filename, separator, title = (
                        match[2].partition(' | ')
                    )

                    child_path = (
                        path.parent / filename.strip()
                    ).resolve()

                    child_base = base + int(match[1]) - 1

                    child = assemble(
                        child_path,
                        child_base,
                        (*stack, path)
                    )

                    if separator:
                        heading = next(
                            (
                                b for b in child['blocks']
                                if b['t'] == 'Header'
                            ),
                            None
                        )

                        if heading is None or not title.strip():
                            raise ValueError(
                                f'Invalid title override: {text}'
                            )

                        heading['c'][2] = [
                            {'t': 'Str', 'c': word}
                            if i % 2 == 0 else {'t': 'Space'}
                            for i, word in enumerate(
                                re.split(r'(\s+)', title.strip())
                            )
                        ]

                    asset_type = child_path.parent.name

                    blocks.append({
                        't': 'Div',
                        'c': [
                            ['', ['included', asset_type], []],
                            child['blocks']
                        ]
                    })

                    continue


        blocks.append(block)

    doc['blocks'] = blocks
    return doc



def render(doc, fmt):
    """Render a Pandoc JSON document to the requested format without wrapping."""
    return pandoc(['-f', 'json', '-t', fmt, '--wrap=none'], json.dumps(doc))


def publish_svg(doc, directory, fmt):
    """Copy source-relative SVGs for HTML; delegate PDF conversion to Pandoc."""
    from urllib.parse import urlparse, unquote
    from urllib.request import url2pathname

    def visit(node):
        if isinstance(node, list):
            return [visit(item) for item in node]
        if not isinstance(node, dict):
            return node
        if node.get('t') == 'Image':
            attrs, _, target = node['c']
            if target[0].startswith('file:') and target[0].lower().endswith('.svg'):
                asset = Path(url2pathname(urlparse(target[0]).path))
                if fmt == 'html5':
                    filename = 'svg-' + hashlib.sha256(asset.read_bytes()).hexdigest() + '.svg'
                    directory.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(asset, directory / filename)
                    target[0] = 'diagrams/' + filename
                    attrs[2].append(['style', 'max-width:100%;height:auto'])
                else:
                    if not shutil.which('rsvg-convert'):
                        raise RuntimeError(f'{asset}: PDF SVG conversion requires rsvg-convert on PATH')
                    target[0] = asset.as_posix()
        return {key: visit(value) for key, value in node.items()}

    return visit(doc)


def render_mermaid(doc, directory, fmt, source, lang):
    """Replace Mermaid blocks in a publication AST, including nested blocks.

    SVG is used for HTML; high-resolution PNG avoids SVG conversion tools
    in the LaTeX pipeline. The original Markdown is never changed.
    """
    def visit(node):
        if isinstance(node, list):
            return [visit(item) for item in node]
        if not isinstance(node, dict):
            return node
        if node.get('t') == 'CodeBlock' and 'mermaid' in node['c'][0][1]:
            attrs, diagram = node['c']
            digest = hashlib.sha256(diagram.encode('utf-8')).hexdigest()
            extension = 'svg' if fmt == 'html5' else 'png'
            filename = f'mermaid-{digest}.{extension}'
            target = directory / filename
            executable = shutil.which('mmdc')
            if not executable:
                raise RuntimeError(f'{source}: Mermaid diagram requires mmdc; '
                                   'install @mermaid-js/mermaid-cli (see README).')
            directory.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as temp:
                input_path = Path(temp) / 'diagram.mmd'
                input_path.write_text(diagram, encoding='utf-8')
                rendered = Path(temp) / filename
                args = [executable, '-i', str(input_path), '-o', str(rendered),
                        '-t', 'neutral', '-b', 'white']
                if extension == 'png':
                    args += ['-s', '3']
                try:
                    subprocess.run(args, check=True, capture_output=True,
                                   text=True, encoding='utf-8', errors='replace')
                    if not rendered.is_file() or not rendered.stat().st_size:
                        raise RuntimeError('renderer produced no image')
                    shutil.copyfile(rendered, target)
                except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
                    detail = getattr(exc, 'stderr', None) or str(exc)
                    raise RuntimeError(f'{source}: Mermaid diagram {digest[:12]}: {detail}') from exc
            alt = dict(attrs[2]).get('alt', 'Diagramme' if lang == 'fr' else 'Diagram')
            if fmt == 'html5':
                return {'t': 'RawBlock', 'c': ['html',
                    f'<p><img src="diagrams/{filename}" alt="{escape(alt, quote=True)}" '
                    'style="max-width:100%;height:auto"></p>']}
            return {'t': 'Para', 'c': [{'t': 'Image', 'c': [
                ['', [], [['width', '65%']]], [{'t': 'Str', 'c': alt}],
                [target.resolve().as_posix(), '']]}]}
        return {key: visit(value) for key, value in node.items()}

    return visit(doc)


LOCALIZATION = json.loads(
    (ROOT / 'localization.json').read_text(encoding='utf-8')
)

LANGUAGES = {
    lang: labels['name']
    for lang, labels in LOCALIZATION.items()
}

def discover_pages():
    """Map (language, content ID) to source paths; reject duplicate IDs.

    README sources represent their containing directory; the root ID is '.'.
    Only languages enabled in localization.json are published."""
    content = ROOT / 'content'
    pages = {}

    for source in sorted(content.rglob('*.md')):
        relative = source.relative_to(content)
        parts = source.stem.rsplit('.', 1)

        if len(parts) != 2:
            continue

        name, lang = parts

        if lang not in LANGUAGES:
            continue

        slug = relative.parent

        if name != 'README':
            slug = slug / name

        key = (lang, slug.as_posix())

        if key in pages:
            raise ValueError(f'Duplicate page: {key}')

        pages[key] = source

    return pages


def page_url(lang, slug):
    """Return a root-relative URL for a language and content ID."""
    if slug == '.':
        return f'/{lang}/'
    return f'/{lang}/{slug}/'


def add_parent_pages(pages):
    """Add missing ancestor index pages in place, using None for implicit sources."""
    for lang, slug in list(pages):
        for parent in Path(slug).parents:
            pages.setdefault((lang, parent.as_posix()), None)

    return pages


def default_title(slug, lang):
    """Return a localized directory title or a humanized final path segment."""
    name = Path(slug).name

    return LOCALIZATION[lang]['navigation'].get(
        name,
        name.replace('-', ' ').capitalize()
    )

def page_link(lang, slug, title):
    """Return an HTML link with escaped URL and title."""
    url = escape(page_url(lang, slug), quote=True)
    return f'<a href="{url}">{escape(title)}</a>'


def breadcrumbs(lang, slug, titles):
    """Render ancestor links and current title; omit navigation on homepages.

    titles maps (language, content ID) to plain-text page titles."""
    if slug == '.':
        return ''

    ancestors = reversed(list(Path(slug).parents))
    links = []

    for parent in ancestors:
        parent = parent.as_posix()
        label = titles[lang, parent]
        links.append(page_link(lang, parent, label))

    links.append(escape(titles[lang, slug]))

    return '<nav>' + ' / '.join(links) + '</nav>\n<hr>'


def child_navigation(lang, slug, titles):
    """Render immediate same-language non-footer children sorted by case-folded title."""
    children = [
        (child, title)
        for (language, child), title in titles.items()
        if language == lang
        and child != slug
        and child not in FOOTER_PAGES
        and Path(child).parent.as_posix() == slug
    ]

    if not children:
        return ''

    children.sort(key=lambda item: item[1].casefold())

    items = [
        f'<li>{page_link(lang, child, title)}</li>'
        for child, title in children
    ]

    return '<ul>\n' + '\n'.join(items) + '\n</ul>'

def footer_navigation(lang, titles):
    """Render common website links in configured order, when localized."""
    links = [
        page_link(lang, slug, titles[lang, slug])
        for slug in FOOTER_PAGES
        if (lang, slug) in titles
    ]
    return '<hr>\n<footer>' + ' | '.join(links) + '</footer>' if links else ''


def pdf_download(lang, slug, destination, title):
    """Return a localized download link if the slug-named PDF exists in destination.

    The suggested filename uses the page title; the server filename stays stable.
    Root pages are excluded. PDF freshness is not checked."""
    if slug == '.':
        return ''

    filename = Path(slug).name + '.pdf'
    pdf = destination / lang / slug / filename

    if not pdf.is_file():
        return ''

    label = LOCALIZATION[lang]['website']['download_pdf']

    download_name = re.sub(r'[<>:"/\\|?*]', '-', title) + '.pdf'

    return (
        f'<p><a href="{escape(filename, quote=True)}" '
        f'download="{escape(download_name, quote=True)}">'
        f'{escape(label)}</a></p>'
    )

def insert_pdf_download(body, download):
    """Insert download HTML after the first H1, or before content if absent."""
    if not download:
        return body

    match = re.search(r'</h1>', body, re.IGNORECASE)

    if match:
        return (
            body[:match.end()]
            + '\n' + download + '\n'
            + body[match.end():]
        )

    return download + '\n' + body

def website(destination):
    """Publish HTML and static assets into destination.

    Collect titles before generating navigation. Existing PDFs are preserved;
    obsolete output files are not removed."""
    from html import unescape

    template = Template(
        (ROOT / 'templates/page.html').read_text(encoding='utf-8')
    )

    pages = add_parent_pages(discover_pages())
    titles = {}
    bodies = {}

    # Render content and collect titles.
    for key, source in pages.items():
        lang, slug = key

        if source is None:
            title = default_title(slug, lang)
            body = f'<h1>{escape(title)}</h1>'
        else:
            doc = assemble(source)
            doc = render_mermaid(doc, destination / lang / slug / 'diagrams',
                                 'html5', source, lang)
            doc = publish_svg(doc, destination / lang / slug / 'diagrams', 'html5')
            body = render(doc, 'html5')

            match = re.search(
                r'<h1[^>]*>(.*?)</h1>', body, re.DOTALL
            )

            title = match.group(1) if match else default_title(slug, lang)
            title = unescape(re.sub(r'<[^>]+>', '', title))

        titles[key] = title
        bodies[key] = body.rstrip()

    # Generate navigation and publish.
    for lang, slug in sorted(pages):
        links = []

        for other, label in LANGUAGES.items():
            if other != lang and (other, slug) in pages:
                url = page_url(other, slug)
                links.append(
                    f'<a href="{url}" lang="{other}">{label}</a>'
                )

        language_switch = (
            '<nav>' + ' | '.join(links) + '</nav>'
            if links else ''
        )

        output = destination / lang / slug / 'index.html'
        output.parent.mkdir(parents=True, exist_ok=True)

        html = template.substitute(
            lang=lang,
            title=escape(titles[lang, slug]),
            breadcrumbs=breadcrumbs(lang, slug, titles),
            content=insert_pdf_download(
                bodies[lang, slug],
                pdf_download(lang, slug, destination, titles[lang, slug])
            ),
            children=child_navigation(lang, slug, titles),
            language_switch=language_switch,
            footer=footer_navigation(lang, titles),
        )

        output.write_text(html, encoding='utf-8')
        print(f'Published: {page_url(lang, slug)}')

    for asset in (ROOT / 'static').iterdir():
        if asset.is_file():
            shutil.copyfile(asset, destination / asset.name)

    print(f'Website generated: {destination}')


def main():
    """Dispatch website or document publication; PDF/TEX receive localized metadata and layout options."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    web = sub.add_parser('website')
    web.add_argument('--output', type=Path, default=ROOT / 'docs')
    doc = sub.add_parser('document')
    doc.add_argument('source', type=Path)
    doc.add_argument('output', type=Path)
    doc.add_argument('--pdf-engine', default='xelatex')
    args = parser.parse_args()
    if args.command == 'website':
        website(args.output)
    else:
        assembled = assemble(args.source)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        options = ['-f', 'json', '-o', str(args.output)]
        if args.output.suffix.lower() in ('.pdf', '.tex'):
            lang = args.source.stem.rsplit('.', 1)[-1]

            if lang not in LOCALIZATION:
                raise ValueError(f'Unsupported publication language: {lang}')

            assembled = render_mermaid(assembled, args.output.parent / 'diagrams',
                                       'latex', args.source, lang)
            assembled = publish_svg(assembled, args.output.parent / 'diagrams', 'latex')
            assembled['meta']['publication-labels'] = {
                't': 'MetaMap',
                'c': {
                    key: {'t': 'MetaString', 'c': value}
                    for key, value in LOCALIZATION[lang]['pdf'].items()
                }
            }
            options += [
                '-M', f'lang={lang}',
                '--pdf-engine', args.pdf_engine,
                '--lua-filter', str(ROOT / 'filters/pdf.lua'),
                '--include-in-header',
                str(ROOT / 'templates/pdf-header.tex'),
                '-V', 'papersize=a4',
                '-V', 'geometry:margin=25mm',
                '-V', 'fontsize=11pt',
                '-V', 'linestretch=1.1',
            ]
                         
        subprocess.run(['pandoc', *options], input=json.dumps(assembled),
                       encoding='utf-8', check=True)


if __name__ == '__main__':
    main()

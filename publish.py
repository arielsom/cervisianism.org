"""Local publisher. Requires Pandoc on PATH; PDF also requires a PDF engine."""
import argparse
import json
from pathlib import Path
import re
import shutil
from string import Template
import subprocess
from html import escape

ROOT = Path(__file__).resolve().parent
READER = 'markdown-smart-auto_identifiers-yaml_metadata_block-implicit_figures'


def pandoc(args, data):
    return subprocess.run(['pandoc', *args], input=data, encoding='utf-8',
                          stdout=subprocess.PIPE, check=True).stdout


def assemble(path, base=1, stack=()):
    """Expand top-level standalone include paragraphs; shift asset headings."""
    path = path.resolve()
    if path in stack:
        raise ValueError(f'Circular inclusion: {path}')
    doc = json.loads(pandoc(['-f', READER, '-t', 'json'],
                            path.read_text(encoding='utf-8')))
    blocks = []
    level = base - 1
    for block in doc['blocks']:
        if block['t'] == 'Header':
            level = block['c'][0] + base - 1
            if level > 6:
                raise ValueError(f'Heading exceeds level 6: {path}')
            block['c'][0] = level
        if block['t'] == 'Para':
            inline = block['c']
            if all(x['t'] in ('Str', 'Space') for x in inline):
                text = ''.join(x['c'] if x['t'] == 'Str' else ' ' for x in inline)
                match = re.fullmatch(r'\{\{include: (.+)\}\}', text)
                if match:
                    child = assemble(path.parent / match[1], level + 1, (*stack, path))
                    blocks.extend(child['blocks'])
                    continue
        blocks.append(block)
    doc['blocks'] = blocks
    return doc


def render(doc, fmt):
    return pandoc(['-f', 'json', '-t', fmt, '--wrap=none'], json.dumps(doc))


def website(destination):
    template = Template((ROOT / 'templates/page.html').read_text(encoding='utf-8'))
    pages = {}
    manifest = json.loads((ROOT / 'publications/website.json').read_text(encoding='utf-8'))
    for page in manifest:
        lang, other, label, title = (page[k] for k in ('lang', 'other', 'label', 'title'))
        body = render(assemble(ROOT / page['source']), 'html5')
        pages[page['output']] = template.substitute(lang=lang, other=other,
            label=label, title=escape(title), content=body.rstrip())
    destination.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (destination / name).write_text(html, encoding='utf-8')
    for asset in (ROOT / 'static').iterdir():
        if asset.is_file():
            shutil.copyfile(asset, destination / asset.name)
    print(f'Website generated: {destination}')


def main():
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
        if args.output.suffix.lower() == '.pdf':
            options += ['--pdf-engine', args.pdf_engine]
        subprocess.run(['pandoc', *options], input=json.dumps(assembled),
                       encoding='utf-8', check=True)


if __name__ == '__main__':
    main()

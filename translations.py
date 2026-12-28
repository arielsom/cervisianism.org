"""Track explicitly reviewed multilingual Markdown revisions (no master language)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
LANGUAGES = ('en', 'fr', 'es')


def discover(root):
    """Map content IDs to language/hash pairs, independent of publication languages.

    Hash UTF-8 text after universal newline normalization; reject duplicate IDs."""
    pages = {}
    for path in sorted((root / 'content').rglob('*.md')):
        match = re.fullmatch(r'(.+)\.([a-z]{2,3}(?:-[A-Za-z0-9]+)?)\.md', path.name)
        if not match:
            continue
        name, lang = match.groups()
        slug = path.relative_to(root / 'content').parent
        if name != 'README':
            slug /= name
        versions = pages.setdefault(slug.as_posix(), {})
        if lang in versions:
            raise ValueError(f'Duplicate source: {slug} ({lang})')
        # Universal newline handling makes Windows and Unix checkouts equivalent.
        versions[lang] = hashlib.sha256(path.read_text(encoding='utf-8').encode('utf-8')).hexdigest()
    return pages


def load(path):
    """Load the version-1 synchronization registry, or return an empty baseline."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('version') != 1:
        raise ValueError('Unsupported synchronization registry version')
    return data['pages']


def status(pages, baseline, languages):
    """Print differences from reviewed hashes and expected languages.

    Return 1 when review or missing sources remain, otherwise 0.
    Hash equality is not a semantic translation check."""
    pending = False
    for slug in sorted(pages.keys() | baseline.keys()):
        current = pages.get(slug, {})
        old = baseline.get(slug, {})
        missing = sorted(set(languages) - current.keys())
        removed = sorted(old.keys() - current.keys())
        added = sorted(current.keys() - old.keys())
        changed = sorted(lang for lang in current.keys() & old.keys() if current[lang] != old[lang])
        parts = []
        if not current:
            parts.append('all sources removed')
        elif not old:
            parts.append('no reviewed baseline')
        else:
            if changed:
                parts.append('modified: ' + ', '.join(changed))
            if added:
                parts.append('new: ' + ', '.join(added))
        if removed:
            parts.append('removed: ' + ', '.join(removed))
        if missing:
            parts.append('missing: ' + ', '.join(missing))
        if changed or added or removed:
            if old and current:
                parts.append('review required')
        pending |= bool(parts)
        print(f'{slug}: {"; ".join(parts) if parts else "synchronized"}')
    return int(pending)


def main():
    """Dispatch status or explicit synchronization of all versions of one ID.

    Sync requires at least two versions and replaces the registry via a temporary file.
    Return 0 for success, 1 for pending status, or 2 for handled errors."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('status')
    check.add_argument('--languages', nargs='+', default=LANGUAGES)
    mark = sub.add_parser('sync', help='Record all existing versions as reviewed and equivalent')
    mark.add_argument('slug', help='Content ID, e.g. technology/techniques/wiping; . for homepage')
    args = parser.parse_args()
    root = args.root.resolve()
    path = root / 'translation' / 'sync.json'
    try:
        pages = discover(root)
        baseline = load(path)
        if args.command == 'status':
            return status(pages, baseline, args.languages)
        slug = args.slug.replace('\\', '/').rstrip('/') or '.'
        if slug not in pages or len(pages[slug]) < 2:
            raise ValueError('Synchronization requires at least two existing language versions')
        baseline[slug] = pages[slug]
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps({'version': 1, 'pages': baseline}, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        temp.replace(path)
        print(f'Recorded reviewed baseline: {slug} ({", ".join(sorted(pages[slug]))})')
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

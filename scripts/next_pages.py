#!/usr/bin/env python3
"""next_pages.py BP[,BP] [--all]   ->  "bp<TAB>slug<TAB>inputs" per page view to capture and score.

A page view is skipped when its last score passed every gate and nothing it is
built from has changed since: its page spec, the components it uses (and what
they import), the files every page shares, and the live capture it is compared
with. A view at its recorded ceiling is skipped on the same terms. Old scores are
judged by today's targets and ceilings (ledger.py). --all lists everything (the final check).
When the reference is Figma, a tablet or mobile view that has no frame is left out and
named on stderr. Desktop is never left out: every page needs that frame.
"""
import hashlib, json, re, sys
from pathlib import Path

import figma_ref
import ledger
import viewports

TYPE = re.compile(r'"type":\s*"js\.([\w-]+)"')
IMPORT = re.compile(r'''(?:components/|['"]\.\./)([\w-]+)''')
MEDIA = re.compile(r'"(/media/[^"]+)"')
SHARED = sorted(p for p in Path('src').rglob('*') if p.is_file() and p.parts[1] != 'components' and p.name != '.DS_Store')


def chrome_for(slug):
    """The header and footer specs around one page: its own page template
    (pageVariant, else the default one), or the regions of an older project."""
    templates = sorted(Path('page-templates').glob('*.json'))
    if not templates:
        return sorted(Path('regions').glob('*.json'))
    page = Path(f'pages/{slug}.json')
    named = json.loads(page.read_text()).get('pageVariant') if page.exists() else None
    if named:
        # canvas validate only notices this when it is signed in to the site.
        return [p for p in templates if p.stem == named] or sys.exit(f"pages/{slug}.json names page template '{named}', but page-templates/{named}.json does not exist")
    # No default marked: any of them could be the site's, so count them all.
    return [p for p in templates if json.loads(p.read_text()).get('default')] or templates


def files_for(slug):
    page = Path(f'pages/{slug}.json')
    specs = [p for p in (page, *chrome_for(slug)) if p.exists()]
    text = ' '.join(p.read_text() for p in specs)
    todo, seen = set(TYPE.findall(text)), set()
    out = set(specs) | {p for p in SHARED if p.exists()}
    while todo:
        name = todo.pop()
        folder = Path('src/components') / name
        if name in seen or not folder.is_dir():
            continue
        seen.add(name)
        for f in folder.rglob('*'):
            if f.is_file() and f.name != 'mocks.json':
                out.add(f)
                if f.suffix in ('.jsx', '.tsx', '.js', '.ts'):
                    todo |= set(IMPORT.findall(f.read_text()))
    out |= {p for m in MEDIA.findall(text) if (p := Path('public' + m)).is_file()}
    return sorted(out)


def fingerprint(slug, bp, size, files, cache):
    h = hashlib.sha256(json.dumps(size, sort_keys=True).encode())
    live = [p for p in (Path(f'recon/screens/{bp}/{slug}.png'), Path(f'recon/render/{slug}.{bp}.json')) if p.is_file()]
    for f in [*files, *live]:
        if f not in cache:
            cache[f] = hashlib.sha256(f.read_bytes()).hexdigest()
        h.update(f'{f} {cache[f]}\n'.encode())
    return h.hexdigest()[:16]


def main():
    args = [a for a in sys.argv[1:] if a != '--all']
    if len(args) != 1:
        sys.exit(__doc__)
    everything, cfg, cache = '--all' in sys.argv, viewports.load(), {}
    book, files, frames = ledger.read(), {}, figma_ref.frames()
    for bp in args[0].split(','):
        if bp not in cfg['viewports']:
            sys.exit(f"unknown viewport {bp} (have: {', '.join(viewports.ordered(cfg))})")
        width, height = (cfg['viewports'][bp][k] for k in ('width', 'height'))
        built = Path('recon/screens') / ('wb' if bp == 'desktop' else f'wb-{bp}')
        for page in json.loads(Path('recon/pages.json').read_text()):
            slug = page['slug']
            if frames is not None and bp != 'desktop' and f'{slug}@{bp}' not in frames:
                print(f'NO FRAME {slug} at {bp}: not scored, check it by eye', file=sys.stderr)
                continue
            if slug not in files:
                files[slug] = files_for(slug)
            now = fingerprint(slug, bp, [width, height], files[slug], cache)
            last = ledger.last(book, slug, width)
            verdict = ledger.judge(last, viewports.target(cfg, bp, slug, book), ledger.ceiling(book, slug, width))[0] if last else ''
            # No picture means the last capture failed, whatever the score before it.
            pictures = all((d / f'{slug}.png').is_file() for d in (built, Path('recon/screens') / bp))
            done = verdict in ('PASS', 'STOP') and pictures and last.get('inputs') == now
            if everything or not done:
                print(bp, slug, now, sep='\t')


if __name__ == '__main__':
    main()

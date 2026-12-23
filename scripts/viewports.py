#!/usr/bin/env python3
"""viewports.py - the one place that knows viewport sizes and score targets.

  viewports.py init [--set BP=WIDTHxHEIGHT:TARGET]... [--page SLUG:BP=TARGET]... [--force]
  viewports.py list                      names, first pass first
  viewports.py get BP width|height       capture size
  viewports.py name WIDTH                1440 -> desktop
  viewports.py target BP SLUG            target in force: page override, else viewport,
                                         capped at the capture ceiling minus 0.5

Reads recon/viewports.json, which holds the user's answer; without it everything
stops. `init` fills in the DEFAULTS below. "desktop" is required: it is the first pass, the others are the second.
"""
import json, re, sys
from pathlib import Path

FILE = Path('recon/viewports.json')
DEFAULTS = {
    'desktop': {'width': 1440, 'height': 900, 'target': 99},
    'tablet': {'width': 768, 'height': 1024, 'target': 80},
    'mobile': {'width': 375, 'height': 812, 'target': 80},
}
# No build reproduces a page exactly: over 104 scores on one 13-page run the best
# was 99.95 and none was 100, so a target of 100 would never let the loop end.
HEADROOM = 0.5


def load():
    if not FILE.exists():
        sys.exit(f'{FILE} is missing: ask the user which screen sizes to match and how closely (SKILL.md Step 0.5), then run scripts/viewports.py init')
    d = json.loads(FILE.read_text())
    return {'viewports': d['viewports'], 'pages': d.get('pages') or {}}


def ordered(cfg):
    return sorted(cfg['viewports'], key=lambda b: (b != 'desktop', -cfg['viewports'][b]['width']))


def asked(cfg, bp, slug=None):
    return (cfg['pages'].get(slug) or {}).get(bp, cfg['viewports'][bp]['target'])


def target(cfg, bp, slug, ledger=None):
    if ledger is None:
        p = Path('recon/parity.json')
        ledger = json.loads(p.read_text()) if p.exists() else {}
    ceiling = (ledger.get('_ceiling') or {}).get('parity', 100)
    return min(asked(cfg, bp, slug), round(ceiling - HEADROOM, 2))


def score(text):
    n = float(text)
    if not 0 < n <= 100:
        sys.exit(f'target {text} is not between 0 and 100')
    return int(n) if n == int(n) else n


def init(args):
    vps, pages, force = {k: dict(v) for k, v in DEFAULTS.items()}, {}, False
    while args:
        a = args.pop(0)
        if a == '--force':
            force = True
        elif a == '--set' and args:
            m = re.fullmatch(r'([a-z][a-z0-9]*)=(\d+)x(\d+):([\d.]+)', args.pop(0))
            if not m or m[1] == 'wb':
                sys.exit('--set wants name=WIDTHxHEIGHT:TARGET, e.g. tablet=768x1024:80')
            vps[m[1]] = {'width': int(m[2]), 'height': int(m[3]), 'target': score(m[4])}
        elif a == '--page' and args:
            m = re.fullmatch(r'([^:]+):([a-z0-9]+)=([\d.]+)', args.pop(0))
            if not m:
                sys.exit('--page wants slug:viewport=TARGET, e.g. home:desktop=99')
            pages.setdefault(m[1], {})[m[2]] = score(m[3])
        else:
            sys.exit(f'unknown argument {a}')
    unknown = {b for p in pages.values() for b in p} - set(vps)
    if unknown:
        sys.exit(f'--page names an unknown viewport: {", ".join(sorted(unknown))}')
    known = Path('recon/pages.json')
    if known.exists() and (bad := set(pages) - {p['slug'] for p in json.loads(known.read_text())}):
        sys.exit(f'--page names a page that is not in recon/pages.json: {", ".join(sorted(bad))}')
    widths = [v['width'] for v in vps.values()]
    if len(set(widths)) != len(widths):
        sys.exit('two viewports share a width; scores are recorded by width')
    if FILE.exists() and not force:
        sys.exit(f'{FILE} exists; --force replaces it (screens of a changed size must be captured again)')
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps({'viewports': vps, 'pages': pages}, indent=1) + '\n')
    for b in ordered({'viewports': vps}):
        print(f"{b}: {vps[b]['width']}x{vps[b]['height']} target {vps[b]['target']}")
    for s, t in pages.items():
        print(f'{s}: {t}')


def main():
    cmd, *args = sys.argv[1:] or ['help']
    if cmd == 'init':
        return init(args)
    cfg = load()
    try:
        if cmd == 'list':
            print('\n'.join(ordered(cfg)))
        elif cmd == 'get':
            print(cfg['viewports'][args[0]][args[1]])
        elif cmd == 'name':
            print(next(b for b, v in cfg['viewports'].items() if v['width'] == int(args[0])))
        elif cmd == 'target':
            print(target(cfg, args[0], args[1]))
        else:
            sys.exit(__doc__)
    except (KeyError, StopIteration, IndexError, ValueError):
        sys.exit(f"unknown viewport in: {' '.join(sys.argv[1:])} (have: {', '.join(ordered(cfg))})")


if __name__ == '__main__':
    main()

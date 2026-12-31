#!/usr/bin/env python3
"""figma_ref.py - use Figma frames as the reference, in place of a live capture.

  figma_ref.py add SLUG VIEWPORT FRAME.png --node ID --text FILE --bands N --images N [--font NAME]...
  figma_ref.py status        which page views have a frame, and which have none

`add` registers one frame. The picture must be exactly as wide as the viewport.
It writes the two files the scorer reads for a live page:
  recon/screens/VIEWPORT/SLUG.png       the frame, without an alpha band
  recon/render/SLUG.VIEWPORT.json       its text lines, picture and section counts
and records the frame in recon/figma.json. next_pages.py leaves out tablet and
mobile views that have no frame, and component_gate.py compares pictures only (a frame has no DOM).

--text    the text a visitor sees, one line per text layer or paragraph, copied from
          get_design_context. Not layer names: those can differ from the text.
--bands   sections in the frame, without header and footer
--images  pictures and logos the build should show as <img>
"""
import argparse, json, re, subprocess, sys, tempfile
from pathlib import Path

import ledger
import viewports

FILE = Path('recon/figma.json')


def frames():
    """{"slug@viewport": {...}} when the reference is Figma, else None."""
    return json.loads(FILE.read_text())['frames'] if FILE.exists() else None


def vips(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"FAIL {' '.join(map(str, cmd[:2]))}: {r.stderr.strip()}")
    return r.stdout.strip()


def add(a):
    cfg = viewports.load()
    if a.viewport not in cfg['viewports']:
        sys.exit(f"FAIL unknown viewport {a.viewport} (have: {', '.join(viewports.ordered(cfg))})")
    if a.slug not in [p['slug'] for p in json.loads(Path('recon/pages.json').read_text())]:
        sys.exit(f'FAIL {a.slug} is not in recon/pages.json')
    if Path(f'recon/spec/{a.slug}.{a.viewport}.json').exists():
        sys.exit(f'FAIL {a.slug} at {a.viewport} was captured from a live site; one run has one reference')
    want, got = cfg['viewports'][a.viewport]['width'], int(vips('vipsheader', '-f', 'width', a.png))
    if got != want:
        sys.exit(f'FAIL {a.png} is {got}px wide, {a.viewport} is {want}. Ask get_screenshot for a maxDimension of at least '
                 'the longer side of the frame. If the frame itself has another width, set the viewport to that width')
    lines = [t for t in (re.sub(r'\s+', ' ', x).strip() for x in Path(a.text).read_text().splitlines()) if t]
    if not lines:
        sys.exit(f'FAIL {a.text} has no text: without it a missing section can go unnoticed')
    shot, render = Path(f'recon/screens/{a.viewport}/{a.slug}.png'), Path(f'recon/render/{a.slug}.{a.viewport}.json')
    for f in (shot, render):
        f.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='figma.') as t:
        flat = f'{t}/flat.v'
        if int(vips('vipsheader', '-f', 'bands', a.png)) in (2, 4):
            vips('vips', 'flatten', a.png, flat, '--background', '255 255 255')
        else:
            vips('vips', 'copy', a.png, flat)
        vips('vips', 'colourspace', flat, shot, 'srgb')
        vips('vips', 'colourspace', flat, f'{t}/g.v', 'b-w')
        mean = float(vips('vips', 'avg', f'{t}/g.v'))
    height = int(vips('vipsheader', '-f', 'height', shot))
    render.write_text(json.dumps({
        'source': 'figma', 'bandCount': a.bands, 'imgCount': a.images, 'visibleImgCount': a.images, 'h1': None,
        'fontsLoaded': sorted({f.lower() for f in a.font}), 'docHeight': height, 'textLines': lines}, indent=1))
    d = json.loads(FILE.read_text()) if FILE.exists() else {'frames': {}}
    d['frames'][f'{a.slug}@{a.viewport}'] = {'node': a.node, 'width': got, 'height': height}
    FILE.write_text(json.dumps(d, indent=1) + '\n')
    # Pinned once, as ceiling.sh does for a live site. No capture ceiling is
    # recorded: a frame cannot be captured twice, so there is nothing to measure.
    with ledger.edit() as p:
        p.setdefault('_ceiling', {'ink': 'light' if mean < 128 else 'dark', 'source': 'figma'})
        p.setdefault('ceilings', {})
    print(f'{a.slug} at {a.viewport}: {got}x{height}, {len(lines)} text lines, {a.images} images, {a.bands} sections')


def status():
    have, cfg = frames(), viewports.load()
    if not have:
        print('no frames registered yet')
        return 1
    bad = 0
    for p in json.loads(Path('recon/pages.json').read_text()):
        for bp in viewports.ordered(cfg):
            f = have.get(f"{p['slug']}@{bp}")
            bad += not f and bp == 'desktop'
            print(f"{p['slug']} at {bp}: " + (f"frame {f['node']}, {f['width']}x{f['height']}" if f else
                  'NO FRAME, ' + ('every page needs one at desktop' if bp == 'desktop' else 'not scored: check it by eye')))
    return 1 if bad else 0


def main():
    if sys.argv[1:] == ['status']:
        return status()
    if sys.argv[1:2] != ['add']:
        sys.exit(__doc__)
    ap = argparse.ArgumentParser(usage=__doc__)
    for k in ('slug', 'viewport', 'png'):
        ap.add_argument(k)
    ap.add_argument('--node', required=True); ap.add_argument('--text', required=True)
    ap.add_argument('--bands', type=int, required=True); ap.add_argument('--images', type=int, required=True)
    ap.add_argument('--font', action='append', default=[])
    add(ap.parse_args(sys.argv[2:]))


if __name__ == '__main__':
    sys.exit(main())

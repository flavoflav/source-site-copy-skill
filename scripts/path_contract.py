#!/usr/bin/env python3
"""path_contract.py - Step 6 gate: every built page's `path` equals the href the
navigation uses for it, and every nav href that targets an in-build page maps
to exactly one page spec. Writes recon/navmap.json (live path -> local path) -
the single seam nav components resolve links through (resolveHref).

Why: one run declared /about-us while the nav pointed at /about; discovered
after the page was built. On Source the menu links must bind to the entity
(entity:<type>/<id>) and the alias is derived - so the local path contract is
what keeps Workbench and Source links pointing at the same page.
"""
import json, re, sys
from pathlib import Path
from urllib.parse import urlparse

def norm(h):
    if not h: return None
    p = urlparse(h).path if h.startswith('http') else h.split('#')[0].split('?')[0]
    return (p.rstrip('/') or '/')

pages = json.load(open('recon/pages.json'))
site_host = urlparse(pages[0]['url']).netloc if pages else ''
live_paths = {norm(p['url']): p['slug'] for p in pages}
spec_paths = {}
for f in sorted(Path('pages').glob('*.json')):
    d = json.load(open(f)); spec_paths[f.stem] = norm(d.get('path'))

hrefs = set()
def collect(x):
    if isinstance(x, dict):
        h = x.get('href') or x.get('url')
        if isinstance(h, str) and (h.startswith('/') or site_host in h): hrefs.add(norm(h))
        for v in x.values(): collect(v)
    elif isinstance(x, list):
        for v in x: collect(v)
for f in ('recon/nav.json', 'recon/footer-nav.json', 'recon/subnav.json'):
    if Path(f).exists(): collect(json.load(open(f)))

fail, navmap = [], {}
for live, slug in live_paths.items():
    declared = spec_paths.get(slug)
    if declared is None: continue                       # not built yet
    navmap[live] = declared
    if declared != live:
        fail.append(f"pages/{slug}.json declares path {declared} but live/nav uses {live}")
for h in sorted(hrefs):
    if h in live_paths and live_paths[h] in spec_paths and spec_paths[live_paths[h]] != h:
        fail.append(f"nav href {h} targets built page {live_paths[h]} whose spec path is {spec_paths[live_paths[h]]}")
Path('recon/navmap.json').write_text(json.dumps({'host': site_host, 'built': navmap}, indent=1))
unref = [s for s, p in spec_paths.items() if p not in hrefs]
print(f"{len(spec_paths)} built pages, {len(hrefs)} nav hrefs, {len(navmap)} mapped -> recon/navmap.json")
if unref: print(f"  note: {len(unref)} built page(s) not linked from any captured nav: {', '.join(unref[:8])}")
for f in fail: print(f"  FAIL {f}")
sys.exit(1 if fail else 0)

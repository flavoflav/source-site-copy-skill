#!/usr/bin/env python3
"""sitemap.py <site-url> [--cap 12] [--all] [--groups 3]

Step 1b page discovery. Reads /sitemap.xml (and sitemap indexes) FIRST - it is
one request and lists every URL, which is what Step 4c content-type discovery
needs. Falls back to recon/nav.json links when there is no sitemap.

Writes recon/pages.json  [{slug, url, title, group}] for the visual clone
(capped, nav-reachable pages first) and recon/urls-all.json with every URL
grouped by path prefix so the user can pick content-type bundles in Step 0.5.
"""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from collections import defaultdict
from urllib.parse import urljoin, urlparse

site = sys.argv[1].rstrip('/') + '/'
cap = int(sys.argv[sys.argv.index('--cap') + 1]) if '--cap' in sys.argv else 12
groups = int(sys.argv[sys.argv.index('--groups') + 1]) if '--groups' in sys.argv else 3
host = urlparse(site).netloc

def fetch(u):
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 site-copy'})
    with urllib.request.urlopen(req, timeout=20) as r: return r.read()

def locs(xml):
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    root = ET.fromstring(xml)
    if root.tag.endswith('sitemapindex'):
        out = []
        for l in root.findall('.//s:loc', ns): out += locs(fetch(l.text.strip()))
        return out
    return [l.text.strip() for l in root.findall('.//s:loc', ns)]

urls = []
for cand in ('sitemap.xml', 'sitemap_index.xml', 'sitemap/sitemap.xml'):
    try: urls = locs(fetch(urljoin(site, cand))); break
    except Exception: continue
source = 'sitemap'
if not urls:
    source = 'nav.json'
    try:
        nav = json.load(open('recon/nav.json'))
        def walk(items):
            for i in items:
                if i.get('href'): yield i['href']
                for c in i.get('columns', []): yield from walk(c.get('links', []))
                yield from walk(i.get('links', []))
        urls = [urljoin(site, h) for h in walk(nav.get('items', []))]
    except FileNotFoundError:
        print('no sitemap and no recon/nav.json - run nav_capture.sh first'); sys.exit(1)
urls = sorted({u.split('#')[0] for u in urls if urlparse(u).netloc == host and not re.search(r'\.(pdf|jpg|png|xml)$', u, re.I)})

def slug(u):
    p = urlparse(u).path.strip('/')
    return 'home' if not p else re.sub(r'[^a-z0-9]+', '-', p.lower()).strip('-')

by_prefix = defaultdict(list)
for u in urls:
    parts = urlparse(u).path.strip('/').split('/')
    by_prefix[parts[0] if len(parts) > 1 else '(top)'].append(u)
json.dump({'source': source, 'count': len(urls), 'byPrefix': by_prefix}, open('recon/urls-all.json', 'w'), indent=1)

# Visual-clone set: home + top-level pages first, then one representative per
# repeated prefix (the bundle candidates), capped. Groups feed capture_all.sh.
top = [u for u in urls if len(urlparse(u).path.strip('/').split('/')) == 1 or urlparse(u).path.strip('/') == '']
reps = [v[0] for k, v in by_prefix.items() if k != '(top)' and len(v) > 1]
picked = []
for u in [site] + top + reps:
    if u not in picked: picked.append(u)
picked = picked[:cap] if '--all' not in sys.argv else urls
pages = [{'slug': slug(u), 'url': u, 'title': slug(u).replace('-', ' ').title(), 'group': (i % groups) + 1} for i, u in enumerate(picked)]
json.dump(pages, open('recon/pages.json', 'w'), indent=1)
print(f"{source}: {len(urls)} urls -> recon/urls-all.json; {len(pages)} pages -> recon/pages.json")
for k, v in sorted(by_prefix.items(), key=lambda kv: -len(kv[1])):
    if len(v) > 1: print(f"  {len(v):3d}x /{k}/...   <- content-type candidate (Step 0.5 asks the user)")

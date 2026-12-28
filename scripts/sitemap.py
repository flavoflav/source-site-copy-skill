#!/usr/bin/env python3
"""sitemap.py <site-url> [--cap 12] [--all] [--groups 3] [--locale xx|all] [--force] [--no-check] [--out DIR]

Step 1b page discovery. Reads the sitemaps named in /robots.txt, then the usual
sitemap paths, FIRST - a handful of requests list every URL, which is what
Step 4c content-type discovery needs. Falls back to recon/nav.json links when
there is no sitemap.

Writes recon/pages.json  [{slug, url, title, group}] for the visual clone
(capped, top-level pages first) and recon/urls-all.json with every URL grouped
by path prefix so the user can pick content-type bundles in Step 0.5.

Language: one language per run. https://site/en/ keeps only /en/ URLs;
https://site/ keeps the default language and leaves out the other languages the
home page declares through hreflang. --locale fr picks one, --locale all keeps
everything. The language segment never counts as a prefix or part of a slug.

Dead links: every picked page is requested once, a second apart, and a 404, a 410
or a bounce to the home page is not picked. Three dead samples in one group mean
the group probably has no detail pages. --no-check skips this.

Live site: requests are a second apart (SITECOPY_FAST=1 removes that). A 429 or
503 writes recon/.live-blocked, which stops the other live scripts too, and this
exits 75; so does starting while such a block is still cooling down (live.sh).

Existing files: a pages.json or urls-all.json this script did not write, or that
was edited since, is kept; the new result goes to *.sitemap.json next to it.
--force replaces it after saving a .bak copy.
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

from keep import place

DELAY = 0 if os.environ.get('SITECOPY_FAST') == '1' else 1.0   # seconds between live requests
FLAG = Path('recon/.live-blocked')   # same file and format as live.sh
LOCALE = re.compile(r'^[a-z]{2}(-[a-z]{2,4})?$', re.I)
SKIP = re.compile(r'\.(pdf|jpe?g|png|gif|webp|svg|mp4|zip|xml)$', re.I)

def stop(why):
    print(f'LIVE SITE BLOCKED: {why}. Wait, then run this again.', file=sys.stderr)
    sys.exit(75)

def refused(code, u):
    FLAG.parent.mkdir(exist_ok=True)
    FLAG.write_text(f'{int(time.time())}\nHTTP {code} on {u}\n')
    stop(f'HTTP {code} on {u}')

def check_block():
    try: since, why = FLAG.read_text().split('\n')[:2]; age = time.time() - int(since)
    except (OSError, ValueError): return
    if age < int(os.environ.get('LIVE_COOLDOWN', 1800)): stop(why)

def fetch(u):
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 site-copy'})
    time.sleep(DELAY)
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.read()
    except urllib.error.HTTPError as ex:
        if ex.code in (429, 503): refused(ex.code, u)
        raise

def bare(host): return re.sub(r'^www\.', '', host.lower())
def segs(u): return [s for s in urlparse(u).path.split('/') if s]

def locs(xml, name, seen):
    """[(url, name of the child sitemap that lists it)]; indexes are followed."""
    root = ET.fromstring(xml.strip())
    found = [e.text.strip() for e in root.findall('.//{*}url/{*}loc') if e.text]
    if not root.tag.endswith('sitemapindex'): return [(u, name) for u in found]
    out = []
    for e in root.findall('.//{*}sitemap/{*}loc'):
        child = (e.text or '').strip()
        if not child or child in seen: continue
        seen.add(child)
        label = re.sub(r'(-?sitemap)?-?\d*\.xml(\.gz)?$', '', urlparse(child).path.rsplit('/', 1)[-1])
        try: out += locs(fetch(child), label or 'sitemap', seen)
        except Exception as ex: print(f'WARN could not read {child}: {ex} - the inventory is incomplete', file=sys.stderr)
    return out

def read_sitemaps(site):
    root = '{0.scheme}://{0.netloc}/'.format(urlparse(site))
    try: named = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', fetch(root + 'robots.txt').decode('utf-8', 'replace'))
    except Exception: named = []
    out, seen = [], set()
    for cand in named:
        if cand in seen: continue
        seen.add(cand)
        try: out += locs(fetch(urljoin(root, cand)), 'sitemap', seen)
        except Exception as ex: print(f'WARN could not read {cand}: {ex}', file=sys.stderr)
    if out: return out
    for base in dict.fromkeys((root, site)):
        for cand in ('sitemap.xml', 'sitemap_index.xml', 'sitemap/sitemap.xml'):
            try: out = locs(fetch(urljoin(base, cand)), 'sitemap', seen)
            except Exception: continue
            if out: return out
    return []

class Alternates(HTMLParser):
    """href of every tag carrying hreflang: <link rel=alternate> and language switchers."""
    def __init__(self): super().__init__(); self.hrefs = []
    def handle_starttag(self, _tag, attrs):
        a = dict(attrs)
        if a.get('hreflang') and a.get('href'): self.hrefs.append(a['href'])

def declared_locales(site):
    try: p = Alternates(); p.feed(fetch(site).decode('utf-8', 'replace'))
    except Exception as ex:
        print(f'WARN could not read {site} for hreflang: {ex}', file=sys.stderr); return set()
    first = [segs(urljoin(site, h))[:1] for h in p.hrefs if bare(urlparse(urljoin(site, h)).netloc) == bare(urlparse(site).netloc)]
    return {s[0].lower() for s in first if s and LOCALE.match(s[0])}

def prefix_of(parts):
    """Parent path, without date folders (/blog/2026/12/x -> blog)."""
    return '/'.join(s for s in parts[:-1] if not s.isdigit()) or '(top)'

def write(name, data, force, out='recon'):
    Path(out).mkdir(parents=True, exist_ok=True)
    place(f'{out}/{name}.json', json.dumps(data, indent=1, ensure_ascii=False) + '\n', 'sitemap', force)

def status(u):
    """HTTP status after redirects; 404 too when a deep page lands on the home page. None: no answer."""
    for method in ('HEAD', 'GET'):                       # some servers answer HEAD wrongly
        time.sleep(DELAY)
        try:
            req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 site-copy'}, method=method)
            with urllib.request.urlopen(req, timeout=20) as r:
                landed = segs(r.url)
                soft = len(segs(u)) > 1 and (not landed or (len(landed) == 1 and LOCALE.match(landed[0])))
                return 404 if soft else r.status
        except urllib.error.HTTPError as ex:
            if ex.code in (429, 503): refused(ex.code, u)
            if method == 'GET' or ex.code == 403: return ex.code
        except Exception: return None

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('site'); ap.add_argument('--cap', type=int, default=12); ap.add_argument('--all', action='store_true')
    ap.add_argument('--groups', type=int, default=3); ap.add_argument('--locale'); ap.add_argument('--force', action='store_true')
    ap.add_argument('--no-check', action='store_true')
    ap.add_argument('--out', default='recon', help='folder for urls-all.json and pages.json; use one per extra language')
    o = ap.parse_args()
    site = o.site.rstrip('/') + '/'
    Path('recon').mkdir(exist_ok=True)
    check_block()

    source, rows = 'sitemap', read_sitemaps(site)
    if not rows:
        source = 'nav.json'
        try: nav = json.load(open('recon/nav.json'))
        except FileNotFoundError: sys.exit('no sitemap and no recon/nav.json - run nav_capture.sh first')
        def walk(items):
            for i in items:
                if i.get('href'): yield i['href'].split('?')[0]
                for c in i.get('columns', []): yield from walk(c.get('links', []))
                yield from walk(i.get('links', []))
        rows = [(urljoin(site, h), 'nav') for h in walk(nav.get('items', []))]
    origin = {}
    for u, sm in rows:
        u = u.split('#')[0]
        if bare(urlparse(u).netloc) == bare(urlparse(site).netloc) and not SKIP.search(urlparse(u).path): origin.setdefault(u, sm)

    # Language scope.
    first = (segs(site)[:1] or [''])[0].lower()
    own = first if LOCALE.match(first) else ''
    want = (o.locale or own).lower()
    others = declared_locales(site) | ({own} if own else set()) | ({want} if want not in ('', 'all') else set())
    def locale_of(u):
        s = (segs(u)[:1] or [''])[0].lower()
        return s if s in others else ''
    found = Counter(locale_of(u) or 'default' for u in origin)
    urls = sorted(u for u in origin if want == 'all' or locale_of(u) == want)
    if not urls: sys.exit(f'no URLs for language "{want or "default"}"; found: {dict(found)}. Use --locale.')
    def path(u): return segs(u)[1:] if want != 'all' and locale_of(u) else segs(u)
    def slug(u): return re.sub(r'[^a-z0-9]+', '-', '/'.join(path(u)).lower()).strip('-') or 'home'

    by_prefix = defaultdict(list)
    for u in urls: by_prefix[prefix_of(path(u))].append(u)
    write('urls-all', {'source': source, 'language': want or 'default', 'count': len(urls), 'byPrefix': by_prefix,
                       'bySitemap': dict(Counter(origin[u] for u in urls)),
                       'otherLanguages': {k: n for k, n in found.items() if want != 'all' and k != (want or 'default')}}, o.force, o.out)

    # Visual-clone set: home + top-level pages first, then one representative per
    # repeated prefix (the bundle candidates), capped. Groups feed capture_all.sh.
    home = next((u for u in urls if not path(u)), site)
    top = [u for u in urls if len(path(u)) == 1]
    bundles = [(k, v) for k, v in by_prefix.items() if k != '(top)' and len(v) > 1]
    if o.all: picked = list(dict.fromkeys([home] + urls))      # capture_all.sh reports dead ones
    else:
        picked, dead, silent = [], [], 0
        def alive(u):
            nonlocal silent
            if o.no_check or silent >= 2: return True
            st = status(u)
            if st is None or st == 403:
                silent = 2 if st else silent + 1
                print(f'WARN {u}: {"HTTP " + str(st) if st else "no answer"}; page not verified' + ('; no more checks this run' if silent >= 2 else ''), file=sys.stderr)
                return True
            silent = 0
            if st in (404, 410): dead.append(u); return False
            return True
        for u in dict.fromkeys([home] + top):
            if len(picked) < o.cap and (u == home or alive(u)): picked.append(u)
        for k, v in bundles:
            if len(picked) >= o.cap: break
            sample = [v[i] for i in sorted({0, len(v) // 2, len(v) - 1})]
            hit = next((u for u in sample if alive(u)), None)
            if hit: picked.append(hit) if hit not in picked else None
            else: print(f'  NO DETAIL PAGES? /{k}/: {len(sample)} of {len(sample)} sampled URLs are dead ({len(v)} in the sitemap). Model it as data; do not build a detail page before checking.')
        if dead: print('  dead, not picked: ' + ', '.join(dead))
    write('pages', [{'slug': slug(u), 'url': u, 'title': slug(u).replace('-', ' ').title(), 'group': (i % o.groups) + 1} for i, u in enumerate(picked)], o.force, o.out)

    print(f'{source}: {len(urls)} urls, language {want or "default"}; {len(picked)} pages picked')
    if want != 'all' and len(found) > 1: print('  left out: ' + ', '.join(f'{k} {n}' for k, n in found.items() if k != (want or 'default')))
    for k, v in sorted(by_prefix.items(), key=lambda kv: -len(kv[1])):
        if k == '(top)' or len(v) < 2: continue
        kinds = ', '.join(sorted({origin[u] for u in v}))
        print(f'  {len(v):3d}x /{k}/...   [{kinds}]  <- content-type candidate (Step 0.5 asks the user)')

if __name__ == '__main__': main()

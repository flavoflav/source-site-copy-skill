#!/usr/bin/env python3
"""classify.py [--label <class-prefix>] [--debug] [slug ...]

Step 2.0 - TEMPLATE AND CHROME CENSUS across every captured page. Mandatory
when the run covers more than 3 pages. Reads recon/spec/<slug>.{desktop,mobile}.json
and recon/html/<slug>.html; writes recon/census.json and prints the report.

Everything here is derived from MEASURED geometry and structural shape, never
from class names, so it works the same on a hand-written theme, a Drupal or
WordPress site, and a Tailwind/CSS-Modules build with hashed classes:

  * page families   - clustered on measured header and footer heights. A shared
                      footer class with two different renders is the trap;
                      the measurement is the truth.
  * band census     - the content column's direct blocks on every page, typed
                      by structural fingerprint (the same shape() Step 1.5's
                      fingerprint.py uses), counted across pages. This is the
                      shared component catalogue: one component per type,
                      built before any page.
  * renders nothing - bands with a 0px rect on live must not become a node.
  * gap histogram   - measured inter-band gaps; the spacer scale comes from it.
  * heroes          - <picture><source srcset> candidates per breakpoint. The
                      runtime img.src is the mobile crop on any responsive site
                      captured at a small viewport; the desktop image lives
                      only in <source>.

--label <prefix>   optional. When the site's CMS stamps a block-type class
                   (e.g. paragraph--type--, wp-block-), instances get that name
                   as a human-readable label next to the shape. It never drives
                   the grouping.
"""
import collections, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fingerprint import shape, loose   # structural fingerprint - class-agnostic

SPEC, HTML = Path('recon/spec'), Path('recon/html')
LABEL = sys.argv[sys.argv.index('--label') + 1] if '--label' in sys.argv else None
DEBUG = '--debug' in sys.argv
slugs = [a for a in sys.argv[1:] if not a.startswith('--') and a != LABEL] or \
        sorted(p.stem.split('.')[0] for p in SPEC.glob('*.desktop.json') if '.wb.' not in p.name)

def walk(n, d=0):
    yield n, d
    for k in n.get('kids') or []: yield from walk(k, d + 1)

def substantial(k, parent_h):
    """A child that carries layout: at least 1px tall and >= 2% of its parent,
    so skip-links, clearfixes and 1x1 tracking pixels do not count as branches."""
    return k['rect']['h'] >= max(1, 0.02 * parent_h)

def chrome(spec):
    """Header and footer rects: the first node whose tag/role says header and
    the last whose tag/role says footer, else the first/last top-level section."""
    secs = spec['sections']
    def find(pred, seq):
        for s in seq:
            for n, _ in walk(s):
                if pred(n): return n['rect']
        return None
    hdr = find(lambda n: n['tag'] == 'header' or n['role'] == 'header', secs) or (secs[0]['rect'] if secs else None)
    ftr = find(lambda n: n['tag'] == 'footer' or n['role'] == 'footer', reversed(secs)) or (secs[-1]['rect'] if secs else None)
    return hdr, ftr

def label(el, depth=0):
    if not LABEL: return None
    for c in el.get('cls') or []:
        if c.startswith(LABEL): return c[len(LABEL):]
    if depth < 2:
        for k in el.get('kids') or []:
            t = label(k, depth + 1)
            if t: return t
    return None

TEXT_ROLES = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'a', 'button', 'li', 'text', 'quote', 'input', 'img'}
MAX_DESCENT = 8

def blocks(n, depth=0):
    """Split a node into its content blocks, structurally.

    Descend while the node's substantial children are a VERTICAL STACK (no two
    share a row) and fewer than half of them are text/media leaves.
    Columns (children sharing rows) are one band, except that a single
    DOMINANT column (>= 60% of the width - the main column beside a sidebar)
    is descended into and the others become bands of their own. Stop when the
    children are mostly text (a prose block, heading + paragraph) or the node
    is a list/table/row/grid. This is the shape a human draws when boxing a
    page into sections, and it needs no class names."""
    ks = [k for k in (n.get('kids') or []) if substantial(k, n['rect']['h'])]
    if not ks or depth >= MAX_DESCENT: return [n]
    if n['role'] in ('list', 'table', 'row', 'grid'): return [n]
    if len(ks) == 1: return blocks(ks[0], depth + 1)
    w = max(n['rect']['w'], 1)
    ordered = sorted(ks, key=lambda k: (k['rect']['y'], k['rect']['x']))
    # A stack is "no two children share a row". Columns fail this on their own,
    # so no width guard is needed - and a narrow skip-link above the header
    # must not stop the page wrapper from being split.
    stacked = all(b['rect']['y'] >= a['rect']['y'] + a['rect']['h'] - 2 for a, b in zip(ordered, ordered[1:]))
    texty = sum(k['role'] in TEXT_ROLES for k in ks) >= len(ks) / 2
    if texty: return [n]
    if stacked:
        return [b for k in ks for b in blocks(k, depth + 1)]
    dominant = [k for k in ks if k['rect']['w'] >= 0.6 * w]
    if len(dominant) == 1:
        return blocks(dominant[0], depth + 1) + [k for k in ks if k is not dominant[0]]
    return [n]

def bands(spec, hdr, ftr):
    """The content blocks between header and footer, in order, with measured gaps."""
    top_y = (hdr['y'] + hdr['h']) if hdr else 0
    bot_y = ftr['y'] if ftr else spec['viewport']['scrollHeight']
    out = []
    for s in spec['sections']:
        r = s['rect']
        if hdr and r['y'] + r['h'] <= top_y: continue      # header (or inside it)
        if ftr and r['y'] >= bot_y: continue                # footer
        for b in blocks(s):
            br = b['rect']
            if ftr and br['y'] >= bot_y: continue
            if hdr and br['y'] + br['h'] <= top_y: continue
            sig = shape(b)
            out.append({'type': loose(sig), 'sig': sig, 'label': label(b), 'y': br['y'], 'h': br['h'], 'w': br['w'],
                        'renders': br['h'] > 0, 'gapAbove': None})
    out.sort(key=lambda b: b['y'])
    prev = None
    for b in out:
        b['gapAbove'] = None if prev is None else b['y'] - prev
        prev = b['y'] + b['h']
    if DEBUG: print(f"    {len(out)} bands: " + ', '.join(b['sig'][:28] for b in out[:8]))
    return out, ((ftr['y'] - prev) if (ftr and prev is not None) else None)

def heroes(slug):
    # The capture's own list covers the whole document (raw_extract.js). The HTML
    # dump is <main> only, so it is the fallback for captures taken before that.
    raw = Path('recon/raw') / f'{slug}.json'
    if raw.exists():
        try:
            listed = json.loads(raw.read_text()).get('pictures')
        except ValueError:
            listed = None
        if isinstance(listed, list):
            return listed
    p = HTML / f'{slug}.html'
    if not p.exists(): return []
    html = p.read_text(errors='replace'); out = []
    for pic in re.finditer(r'<picture\b(.*?)</picture>', html, re.S):
        cands = {}
        for src in re.finditer(r'<source\b([^>]*)>', pic.group(1)):
            a = src.group(1)
            mq = re.search(r'media="([^"]*)"', a); ss = re.search(r'srcset="([^"]*)"', a, re.S)
            if not ss: continue
            url = ss.group(1).strip().split(',')[0].strip().split()[0]
            key = 'desktop' if (mq and 'min-width' in mq.group(1)) else ('mobile' if (mq and 'max-width' in mq.group(1)) else 'any')
            cands.setdefault(key, url)
        img = re.search(r'<img\b[^>]*src="([^"]*)"', pic.group(1))
        cands['imgSrc'] = img.group(1) if img else None
        out.append(cands)
    return out

rows = []
for slug in slugs:
    d = json.load(open(SPEC / f'{slug}.desktop.json'))
    mp = SPEC / f'{slug}.mobile.json'; m = json.load(open(mp)) if mp.exists() else None
    hd, fd = chrome(d)
    if DEBUG: print(f"{slug}: header={hd} footer={fd} scrollH={d['viewport']['scrollHeight']}")
    bd, tail = bands(d, hd, fd)
    row = {'slug': slug, 'header': hd, 'footer': fd, 'scrollHeight': d['viewport']['scrollHeight'],
           'bands': bd, 'tailGap': tail, 'heroes': heroes(slug),
           'census': dict(collections.Counter(b['type'] for b in bd))}
    if m:
        hm, fm = chrome(m); row['mobile'] = {'header': hm, 'footer': fm, 'scrollHeight': m['viewport']['scrollHeight']}
    rows.append(row)

# Families: cluster on measured chrome (header h, footer h) to the nearest 8px.
def key(r): return (round((r['header'] or {}).get('h', 0) / 8), round((r['footer'] or {}).get('h', 0) / 8))
fam = collections.defaultdict(list)
for r in rows: fam[key(r)].append(r['slug'])
families = [{'id': chr(65 + i), 'headerH': k[0] * 8, 'footerH': k[1] * 8, 'pages': v}
            for i, (k, v) in enumerate(sorted(fam.items(), key=lambda kv: -len(kv[1])))]
for f in families:
    for s in f['pages']: next(r for r in rows if r['slug'] == s)['family'] = f['id']

census = collections.Counter(); pages_by_type = collections.defaultdict(set); empty = set()
labels = collections.defaultdict(collections.Counter); example = {}
for r in rows:
    for b in r['bands']:
        census[b['type']] += 1; pages_by_type[b['type']].add(r['slug'])
        if b['label']: labels[b['type']][b['label']] += 1
        example.setdefault(b['type'], b['sig'])
        if not b['renders']: empty.add(b['type'])
gaps = collections.Counter(b['gapAbove'] for r in rows for b in r['bands'] if b['gapAbove'] is not None and 0 <= b['gapAbove'] < 400)
out = {'families': families,
       'bandCensus': [{'type': t, 'exampleSig': example[t], 'labels': dict(labels[t]), 'count': c, 'pages': sorted(pages_by_type[t])} for t, c in census.most_common()],
       'rendersNothing': sorted(empty), 'gapHistogram': [{'px': g, 'count': c} for g, c in gaps.most_common(20)], 'pages': rows}
Path('recon/census.json').write_text(json.dumps(out, indent=1))

print(f"{len(rows)} pages, {len(families)} chrome famil{'y' if len(families)==1 else 'ies'} (clustered on MEASURED header/footer height, never class names):")
for f in families:
    print(f"  family {f['id']}: header {f['headerH']}px footer {f['footerH']}px  x{len(f['pages'])}  {', '.join(f['pages'][:8])}{' ...' if len(f['pages'])>8 else ''}")
if len(families) > 1: print("  >1 family => one page template per family; pages outside the default family name theirs (references/page-templates.md).")
print(f"\nband census ({len(census)} structural types across all pages) - one component per type, built BEFORE any page:")
for t, c in census.most_common(40):
    lab = (' [' + ', '.join(f'{k} x{v}' for k, v in labels[t].most_common(3)) + ']') if labels[t] else ''
    print(f"  {c:3d}x on {len(pages_by_type[t]):2d} page(s)  {example[t][:60]}{lab}{'   <- renders NOTHING on live: emit no node' if t in empty else ''}")
print("\ninter-band gaps (measured, px x count) - the spacer scale comes from THIS, not a design-system scale:")
print('  ' + '  '.join(f"{g['px']}x{g['count']}" for g in out['gapHistogram'][:14]))
bad = [r['slug'] for r in rows if any(h.get('imgSrc') and h.get('desktop') and h['imgSrc'] != h['desktop'] for h in r['heroes'])]
if bad: print(f"\nHERO TRAP: {len(bad)} page(s) where <picture> desktop <source> differs from img.src (runtime src is the mobile crop): {', '.join(bad[:10])}\n  -> build hero props from census.json pages[].heroes, never from recon/raw imgs.")
print("\nwrote recon/census.json")

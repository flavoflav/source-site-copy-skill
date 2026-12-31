#!/usr/bin/env python3
"""fingerprint.py — group top-level sections across pages by structural shape.
Writes recon/catalog-proposal.json and prints a ranked table. Step 2 reconciles it into components.md/catalog.json."""
import json, re
from collections import defaultdict
from pathlib import Path

SPEC = Path('recon/spec')
DEPTH = 3
VARIANT_KEYS = ['flexDirection','justifyContent','alignItems','textAlign','backgroundColor','backgroundImage','gridTemplateColumns','color']

def shape(node, depth=0):
    """'row[h2 p a*] grid[box[img h3 p]*]' — role + bracketed child shapes, runs of identical siblings collapsed to '*'."""
    if depth >= DEPTH or not node.get('kids'):
        return node['role']
    parts, prev, run = [], None, 0
    for k in node['kids']:
        s = shape(k, depth + 1)
        if s == prev: run += 1; continue
        if prev is not None: parts.append(prev + ('*' if run > 1 else ''))
        prev, run = s, 1
    if prev is not None: parts.append(prev + ('*' if run > 1 else ''))
    return f"{node['role']}[{' '.join(parts)}]"

def loose(sig):
    """Looser key for near-matches: drop repeat markers and collapse text-ish leaves."""
    return re.sub(r'\b(p|text|a|button)\b', 't', sig.replace('*', ''))

def collect():
    groups = defaultdict(list)
    for p in sorted(SPEC.glob('*.desktop.json')):
        if '.wb.' in p.name: continue          # a build capture is not a live page
        slug = p.stem.split('.')[0]
        spec = json.loads(p.read_text())
        for i, sec in enumerate(spec['sections']):
            sig = shape(sec)
            groups[loose(sig)].append({
                'page': slug, 'index': i, 'sig': sig,
                'y0': sec['rect']['y'], 'y1': sec['rect']['y'] + sec['rect']['h'], 'h': sec['rect']['h'],
                'styles': {**{k: sec.get('s', {}).get(k) for k in VARIANT_KEYS},
                           'gridColumns': max([len(n['s']['gridTemplateColumns'].split()) for n, _ in _walk(sec) if n.get('s', {}).get('gridTemplateColumns')] or [0])},
                'heading': next((k.get('text') for k, _ in _walk(sec) if k.get('role') in ('h1','h2','h3') and k.get('text')), None),
            })
    return groups

def _walk(n, d=0):
    yield n, d
    for k in n.get('kids', []): yield from _walk(k, d + 1)

def main():
    groups = collect()
    n_pages = len([p for p in SPEC.glob('*.desktop.json') if '.wb.' not in p.name])
    out = []
    for key, inst in groups.items():
        pages = sorted({i['page'] for i in inst})
        variants = {}
        for k in VARIANT_KEYS + ['gridColumns']:
            vals = {str(i['styles'].get(k)) for i in inst}
            if len(vals) > 1: variants[k] = sorted(vals)
        cls = 'common' if len(pages) == n_pages else ('shared' if len(pages) >= max(2, n_pages * 0.25) else 'unique')
        out.append({'shape': key, 'exampleSig': inst[0]['sig'], 'class': cls, 'count': len(inst), 'pages': pages,
                    'variants': variants, 'instances': inst})
    out.sort(key=lambda g: (-len(g['pages']), -g['count']))
    Path('recon/catalog-proposal.json').write_text(json.dumps(out, indent=2))
    print(f"{'inst':>4} {'pages':>5}  class    shape (example heading)")
    for g in out:
        head = next((i['heading'] for i in g['instances'] if i['heading']), '')
        print(f"{g['count']:>4} {len(g['pages']):>5}  {g['class']:<8} {g['exampleSig'][:80]}  «{(head or '')[:30]}»")
        if g['variants']: print(f"{'':>20}variants: " + '; '.join(f"{k}={'|'.join(v)}" for k, v in g['variants'].items()))

if __name__ == '__main__':
    main()

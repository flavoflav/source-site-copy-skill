#!/usr/bin/env python3
"""prose_verify.py <slug> [--bp desktop] [--roles p,li,h2,h3,h4,a,quote,img]

Per-declaration verification of hand-authored global text rules (the `.prose`
block, list boxes, figure/img boxes) against live - the Step 5 numeric gate
applied to global.css. Compares, per text role, the MOST COMMON computed value
on live vs on the build for size, line-height, weight, margins, padding, and
reports every mismatch.

Why: a hand-written .prose shipped five wrong values, each small, each
compounding down a long page (li line-height alone: 17 points desktop / 30
mobile on a 47-row page). And: when live computes `normal`, ship `normal` - a
fixed length measured from one sample row is wrong for every other row.
"""
import collections, json, sys
from pathlib import Path

slug = sys.argv[1]
bp = sys.argv[sys.argv.index('--bp') + 1] if '--bp' in sys.argv else 'desktop'
roles = (sys.argv[sys.argv.index('--roles') + 1] if '--roles' in sys.argv else 'p,li,h2,h3,h4,a,quote,img,list').split(',')
KEYS = ['fontSize', 'lineHeight', 'fontWeight', 'fontFamily', 'marginTop', 'marginBottom', 'paddingLeft', 'letterSpacing', 'maxWidth']

def walk(n):
    yield n
    for k in n.get('kids') or []: yield from walk(k)

def modes(path):
    d = json.load(open(path)); acc = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for s in d['sections']:
        for n in walk(s):
            if n['role'] in roles:
                for k in KEYS:
                    acc[n['role']][k][n.get('s', {}).get(k, 'normal' if k == 'lineHeight' else '0px' if k.endswith(('Top', 'Bottom', 'Left')) else 'default')] += 1
    return {r: {k: c.most_common(1)[0] for k, c in ks.items()} for r, ks in acc.items()}

live = modes(f'recon/spec/{slug}.{bp}.json'); wb = modes(f'recon/spec/{slug}.wb.{bp}.json')
bad = 0
for r in roles:
    if r not in live: continue
    for k, (lv, ln) in live[r].items():
        wv, wn = wb.get(r, {}).get(k, ('<absent>', 0))
        if k == 'fontFamily' and lv != '<absent>' and wv != '<absent>' and lv.split(',')[0].strip(' "\'').lower() == wv.split(',')[0].strip(' "\'').lower(): continue
        if lv != wv:
            bad += 1
            hint = '  <- live computes normal: ship `normal`, not a measured px' if lv == 'normal' else ''
            print(f"  {r:5} {k:14} live {lv!s:>22} (x{ln})   wb {wv!s:>22} (x{wn}){hint}")
print(f"{slug}.{bp}: {bad} prose declaration mismatch(es)" + ("" if bad else " - global text rules match live"))
sys.exit(1 if bad else 0)

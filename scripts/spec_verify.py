#!/usr/bin/env python3
"""spec_verify.py — does this spec actually describe the whole page?

Run after every capture, before Step 2 uses the spec for anything.

The extractor can silently emit a partial page: root it wrongly and whole CMS
regions vanish; hit a float-collapsed column and its entire subtree goes with
it. Nothing downstream can tell — the token histogram just reports fewer roles,
and the fingerprint proposes fewer components. This is the gate that notices.

usage: spec_verify.py recon/spec/<slug>.desktop.json [--min-coverage 0.90]
exit 0 = plausible, 1 = the spec is missing page.
"""
import json, sys

path = sys.argv[1]
min_cov = 0.90
if '--min-coverage' in sys.argv:
    min_cov = float(sys.argv[sys.argv.index('--min-coverage') + 1])

d = json.load(open(path))
doc_h = d['viewport']['scrollHeight']
doc_w = d['viewport']['w']

def walk(n):
    yield n
    for k in n.get('kids', []):
        yield from walk(k)

nodes = [n for s in d['sections'] for n in walk(s)]
if not nodes:
    print(f"FAIL {path}: no nodes at all")
    sys.exit(1)

# Vertical coverage: the union of section bands against the document height.
bands = sorted((s['rect']['y'], s['rect']['y'] + s['rect']['h']) for s in d['sections'])
merged, cov = [], 0
for y0, y1 in bands:
    if merged and y0 <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], y1))
    else:
        merged.append((y0, y1))
for y0, y1 in merged:
    cov += max(0, y1 - y0)
coverage = cov / doc_h if doc_h else 0

widest = max(n['rect']['w'] for n in nodes)
problems = []
if coverage < min_cov:
    problems.append(f"vertical coverage {coverage:.1%} < {min_cov:.0%} "
                    f"({cov}px of {doc_h}px) — regions are missing from the spec")
if widest < doc_w * 0.9:
    problems.append(f"widest node {widest}px vs viewport {doc_w}px — "
                    f"no full-bleed section captured; the walk is probably rooted too deep")
# Node floor scales with page height: a short contact/disclaimer page is
# legitimately thin. Below 2000px it is a warning, not a failure.
if len(nodes) < 25:
    msg = f"only {len(nodes)} nodes — implausibly thin for a {doc_h}px page"
    if doc_h > 2000: problems.append(msg)
    else: print(f"  WARN {msg} (short page; not failing)")

print(f"{path}: {len(d['sections'])} sections, {len(nodes)} nodes, "
      f"{coverage:.1%} vertical coverage, widest {widest}px")
for p in problems:
    print(f"  FAIL {p}")
sys.exit(1 if problems else 0)

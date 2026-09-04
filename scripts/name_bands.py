#!/usr/bin/env python3
"""name_bands.py <slug> <regions.json>

Joins the dirty bands from diff_bands.py against recon/catalog.json "regions" so
deltas are reported as COMPONENT NAMES, not pixel coordinates. Stage 4 of the
measurement reference describes this join in prose; this is it, so the model
never re-walks a 15,000px page to work out which component owns a band.

Writes <regions>-named.json and prints the ranked list.
"""
import json, sys

slug, regions_path = sys.argv[1], sys.argv[2]
cat = json.load(open('recon/catalog.json'))
r = json.load(open(regions_path))

owners = []
for name, v in cat.items():
    span = (v.get('regions') or {}).get(slug)
    if span:
        owners.append((name, span[0], span[1]))

out = []
for b in r['bands'][:12]:
    hit = [n for n, y0, y1 in owners if not (b['y1'] < y0 or b['y0'] > y1)]
    out.append({**b, "components": hit or ["<unmapped>"]})

for b in out:
    print(f"  y{b['y0']:>6}-{b['y1']:<6} {b['diffPx']:>9} px  {', '.join(b['components'])}")
if any(b['components'] == ['<unmapped>'] for b in out):
    print("  NOTE: <unmapped> bands mean catalog.json has no `regions` entry covering "
          "that y-span for this page — fill it in, or the ranking cannot name components.")
json.dump(out, open(regions_path.replace('.json', '-named.json'), 'w'), indent=1)

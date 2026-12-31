#!/usr/bin/env python3
"""content_check.py <slug> <viewport>

Stage 3b, content-rendered assertion. For every text-bearing string prop in
pages/<slug>.json and the page template around it, assert the text actually appears in the
build's rendered innerText (recon/render/<slug>.wb.<bp>.json textDigest).

Why: a component that never reads one of its props renders a band with most of
its content missing, and the pixel score cannot tell. One run shipped a card
variant that ignored `body`: a 1584px band with 1384px of content absent, and
"nothing to score". This catches it mechanically.
"""
import html, json, re, sys
from pathlib import Path

from next_pages import chrome_for

slug, bp = sys.argv[1], sys.argv[2]
r = Path(f'recon/render/{slug}.wb.{bp}.json')
if not r.exists(): print(f"no {r} - capture the build side first"); sys.exit(0)
digest = re.sub(r'\s+', ' ', json.load(open(r)).get('textDigest', '')).lower()
if not digest: print("render json has no textDigest - update render_assert.js"); sys.exit(0)

def strings(x, path='', out=None):
    out = [] if out is None else out
    if isinstance(x, dict):
        for k, v in x.items(): strings(v, f'{path}.{k}' if path else k, out)
    elif isinstance(x, list):
        for i, v in enumerate(x): strings(v, f'{path}[{i}]', out)
    elif isinstance(x, str):
        t = re.sub(r'<[^>]+>', ' ', x); t = html.unescape(t); t = re.sub(r'\s+', ' ', t).strip()
        looks_css = ('{' in x and '}' in x and ':' in x) or x.lstrip().startswith(('.', '@', '#')) and '{' in x
        if len(t.split()) >= 4 and not looks_css and not re.match(r'^(https?:|/|#|[\w-]+\.(png|jpg|svg|gif))', x.strip()):
            out.append((path, t))
    return out

specs = [Path(f'pages/{slug}.json')] + chrome_for(slug)
missing, total = [], 0
for f in specs:
    if not f.exists(): continue
    for path, t in strings(json.load(open(f)).get('elements', {})):
        total += 1
        probe = t[:60].lower()
        if probe not in digest:
            # try a shorter, punctuation-free probe before failing
            p2 = re.sub(r'[^a-z0-9 ]', '', probe)[:40].strip()
            if not p2 or p2 not in re.sub(r'[^a-z0-9 ]', '', digest):
                missing.append((f.name, path, t[:70]))
print(f"{slug}.{bp}: {total - len(missing)}/{total} text props rendered")
for f, p, t in missing[:25]:
    print(f"  NOT RENDERED  {f} {p}: \"{t}\"")
if missing: print("  -> the component instance drops this prop (a variant that never reads it, a slot not rendered). Fix the component, not the score.")
sys.exit(1 if missing else 0)

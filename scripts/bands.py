#!/usr/bin/env python3
"""bands.py - the shared band layer for multi-page runs (Step 2 output, Step 6
input). Import it from every scripts/build_<slug>.py. Two pages with the same
live band type must produce the same node shape: one band key, N content sets,
never N designs.

  recon/bands.json      {"<bandKey>": {"component": "...", "props": {...},
                          "slots": {...}, "provenBy": "scripts/build_<slug>.py"}}
  gap recipes           {"gapRecipes": {"60": ["section_gap"], ...},
                          "spacerSteps": {"section_gap": 60, ...}}

`lift()` is the ONE place live rich-text markup becomes a prose string;
`gap()` raises on an unknown gap instead of guessing, so every page expresses
the same measured gap the same way; `band()` instantiates a catalogued band
with this page's content.
"""
import copy, html as _html, json, re
from pathlib import Path
from pagelib import node

_REG = json.load(open('recon/bands.json')) if Path('recon/bands.json').exists() else {}
KEEP_ATTRS = {'href', 'src', 'alt', 'width', 'height', 'target', 'colspan', 'rowspan', 'datetime'}
KEEP_STYLE = ('list-style-type', 'text-align', 'width', 'height')     # layout-bearing only

def lift(html_fragment, localize=None):
    """Live HTML -> prose-ready HTML. Drops class hooks, data-*, title, rel and
    editor colour/font inline styles (our .prose sets the measured values and an
    inline copy outranks them); keeps structural attributes and layout-bearing
    inline style. `localize(href)` rewrites in-build links (recon/navmap.json)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html_fragment, 'html.parser')
    for el in soup.find_all(True):
        attrs = {}
        for k, v in el.attrs.items():
            if k in KEEP_ATTRS: attrs[k] = v
            elif k == 'style':
                kept = [d for d in str(v).split(';') if d.split(':')[0].strip() in KEEP_STYLE]
                if kept: attrs['style'] = ';'.join(x.strip() for x in kept)
        if localize and 'href' in attrs: attrs['href'] = localize(attrs['href'])
        el.attrs = attrs
    out = str(soup)
    return re.sub(r'\s+', ' ', out).strip()

def gap(px):
    recipes = _REG.get('gapRecipes', {}); steps = _REG.get('spacerSteps', {})
    if str(px) not in recipes:
        raise KeyError(f"no recipe for a {px}px gap - add it to recon/bands.json#gapRecipes (and a spacer step if needed) so every page expresses it the same way")
    return [node('spacer', {'height': h}) for h in recipes[str(px)]]

def band(key, **content):
    """Instantiate catalogued band `key` with this page's content (props/slots override)."""
    if key not in _REG: raise KeyError(f"band {key!r} not in recon/bands.json - catalogue it (with provenBy) before using it")
    b = copy.deepcopy(_REG[key])
    props = {**b.get('props', {}), **{k: v for k, v in content.items() if k != 'slots'}}
    slots = {**b.get('slots', {}), **content.get('slots', {})}
    return node(b['component'], props, slots)

def hold_height(desktop_px, mobile_px=None):
    """Third-party embed policy: hold the measured height, draw nothing. Uses a
    `placeholder` component with responsive heights (build one: an empty div
    with h-[Npx] md:h-[Mpx]). Never fabricate a substitute - one probed worse than white."""
    return node('placeholder', {'desktopHeight': desktop_px, 'mobileHeight': mobile_px or desktop_px})

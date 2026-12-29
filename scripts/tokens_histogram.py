#!/usr/bin/env python3
"""tokens_histogram.py — derive recon/tokens.json from recon/spec/*.desktop.json (+ mobile).
Every token carries a usage count. Names are suggested, not authoritative — rename in Step 3."""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

SPEC = Path('recon/spec')
TEXT_ROLES = {'h1','h2','h3','h4','h5','h6','p','a','button','li','text','quote','input'}

def px(v):
    m = re.match(r'^(-?\d+(?:\.\d+)?)px$', v or '')
    return round(float(m.group(1))) if m else None

def walk(node, depth=0):
    yield node, depth
    for k in node.get('kids', []):
        yield from walk(k, depth + 1)

def rgb_hex(v):
    m = re.match(r'rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)', v or '')
    if not m: return None
    r, g, b, a = m.groups()
    if a is not None and float(a) == 0: return None
    h = '#%02x%02x%02x' % (int(r), int(g), int(b))
    return h if a in (None, '1') else f'{h}@{a}'

def load(bp):
    for p in sorted(SPEC.glob(f'*.{bp}.json')):
        if '.wb.' in p.name: continue          # a build capture is not a live page
        yield p.stem.split('.')[0], json.loads(p.read_text())

def histogram(bp):
    typ, space, bg, fg, border, containers, radii, shadows, gaps, cols, bandgaps = (Counter() for _ in range(11))
    examples = defaultdict(list)
    for slug, spec in load(bp):
        # Measured vertical gaps between consecutive sibling rects (sections and
        # their children). The spacer scale is derived from THIS histogram - a
        # design-system scale rounded to the nearest step drifted 44px into the
        # footer across one 11-spacer page.
        for parent in [{'kids': spec['sections']}] + [n for n, _ in walk({'kids': spec['sections']}) if n.get('kids')]:
            ks = parent.get('kids') or []
            for a, b in zip(ks, ks[1:]):
                g = b['rect']['y'] - (a['rect']['y'] + a['rect']['h'])
                if 0 < g < 400: bandgaps[g] += 1
        for n, depth in walk({'kids': spec['sections']}):
            s = n.get('s', {})
            fam = (s.get('fontFamily') or '').split(',')[0].strip(' "\'')
            if n.get('role') in TEXT_ROLES and n.get('text') and s.get('fontSize'):
                key = (fam, px(s['fontSize']), s.get('fontWeight', '400'), px(s.get('lineHeight')) or s.get('lineHeight'), s.get('letterSpacing', 'normal'), s.get('textTransform', 'none'))
                typ[key] += 1
                if len(examples[('type', key)]) < 3: examples[('type', key)].append(f'{slug}:{n["role"]}:{n["text"][:40]}')
            for k in ('paddingTop','paddingRight','paddingBottom','paddingLeft','marginTop','marginBottom'):
                v = px(s.get(k))
                if v: space[v] += 1
            for k in ('gap','rowGap','columnGap'):
                for part in (s.get(k) or '').split():
                    v = px(part)
                    if v: gaps[v] += 1
            if s.get('gridTemplateColumns'):
                cols[len(s['gridTemplateColumns'].split())] += 1
            c = rgb_hex(s.get('backgroundColor'))
            if c: bg[c] += n['rect']['w'] * n['rect']['h'] // 10000   # weight by area — a full-bleed band matters more than a badge
            c = rgb_hex(s.get('color'))
            if c and n.get('text'): fg[c] += 1
            c = rgb_hex(s.get('borderColor'))
            if c and (s.get('borderTopWidth') or s.get('borderBottomWidth')): border[c] += 1
            mw = px(s.get('maxWidth'))
            if mw and mw > 480: containers[mw] += 1
            r = s.get('borderRadius')
            if r and r != '0px': radii[r] += 1
            if s.get('boxShadow'): shadows[s['boxShadow']] += 1
    return dict(type=typ, spacing=space, gaps=gaps, bandGaps=bandgaps, gridColumns=cols, backgrounds=bg, text=fg, borders=border, containers=containers, radii=radii, shadows=shadows), examples

def name_type_roles(typ):
    """Suggest role names: biggest size that is used as h1 → display/h1, etc. Heuristic; rename by hand."""
    ranked = sorted(typ.items(), key=lambda kv: (-kv[0][1], -kv[1]))
    out, seen_sizes = [], set()
    for (fam, size, weight, lh, ls, tt), count in ranked:
        out.append({'family': fam, 'size': size, 'weight': weight, 'lineHeight': lh, 'letterSpacing': ls, 'transform': tt, 'count': count})
    return out

def main():
    desk, ex = histogram('desktop')
    mob, _ = histogram('mobile')
    tokens = {
        'source': 'measured from recon/spec — counts are occurrences across all captured pages',
        'type': {
            'desktop': name_type_roles(desk['type']),
            'mobile': name_type_roles(mob['type']),
            'families': Counter(k[0] for k in desk['type'].elements()).most_common(),
        },
        'spacing': [{'px': v, 'count': c} for v, c in desk['spacing'].most_common(24)],
        'gaps': [{'px': v, 'count': c} for v, c in desk['gaps'].most_common(12)],
        'bandGaps': [{'px': v, 'count': c} for v, c in desk['bandGaps'].most_common(16)],
        'gridColumns': [{'columns': v, 'count': c} for v, c in desk['gridColumns'].most_common()],
        'containers': [{'px': v, 'count': c} for v, c in desk['containers'].most_common(6)],
        'colors': {
            'backgrounds': [{'hex': v, 'areaWeight': c} for v, c in desk['backgrounds'].most_common(12)],
            'text': [{'hex': v, 'count': c} for v, c in desk['text'].most_common(12)],
            'borders': [{'hex': v, 'count': c} for v, c in desk['borders'].most_common(6)],
        },
        'radii': [{'value': v, 'count': c} for v, c in desk['radii'].most_common(8)],
        'shadows': [{'value': v, 'count': c} for v, c in desk['shadows'].most_common(6)],
        'examples': {f'{k[0]}:{k[1]}': v for k, v in ex.items()},
    }
    Path('recon/tokens.json').write_text(json.dumps(tokens, indent=2))
    # Console summary — what a human needs to sanity-check in ten seconds.
    print('TYPE (desktop, by size):')
    for t in tokens['type']['desktop'][:14]:
        print(f"  {t['size']:>3}px/{t['lineHeight']}  w{t['weight']:<4} {t['family']:<22} ×{t['count']}")
    print('SPACING:', ' '.join(f"{s['px']}×{s['count']}" for s in tokens['spacing'][:12]))
    print('GAPS:   ', ' '.join(f"{s['px']}×{s['count']}" for s in tokens['gaps'][:8]))
    print('BAND GAPS (measured; the spacer scale):', ' '.join(f"{s['px']}×{s['count']}" for s in tokens['bandGaps'][:12]))
    print('CONTAINERS:', ' '.join(f"{s['px']}×{s['count']}" for s in tokens['containers']))
    print('BG:', ' '.join(f"{c['hex']}" for c in tokens['colors']['backgrounds'][:8]))
    print('TEXT:', ' '.join(f"{c['hex']}×{c['count']}" for c in tokens['colors']['text'][:8]))

if __name__ == '__main__':
    sys.exit(main())

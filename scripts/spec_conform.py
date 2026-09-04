#!/usr/bin/env python3
"""spec_conform.py LIVE.json WB.json [--section N] [--tol 2] [--sections-only]
Compare a Workbench render against the live structural spec, numerically."""
import argparse, json, re, sys
from itertools import zip_longest

PX_KEYS = ['paddingTop','paddingRight','paddingBottom','paddingLeft','marginTop','marginBottom','gap','rowGap','columnGap','maxWidth','minHeight','borderRadius','borderTopWidth','borderBottomWidth']
TYPE_KEYS = ['fontSize','lineHeight','fontWeight','letterSpacing','textTransform','textAlign','fontFamily']
LAYOUT_KEYS = ['display','flexDirection','justifyContent','alignItems','gridTemplateColumns','objectFit']
COLOR_KEYS = ['backgroundColor','color','borderColor']

def px(v):
    m = re.match(r'^(-?\d+(?:\.\d+)?)px', str(v or ''))
    return float(m.group(1)) if m else None

def rgb(v):
    m = re.match(r'rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)', str(v or ''))
    return tuple(int(x) for x in m.groups()[:3]) if m else None

def color_close(a, b):
    ra, rb = rgb(a), rgb(b)
    if ra is None or rb is None: return (a or 'rgba(0, 0, 0, 0)') == (b or 'rgba(0, 0, 0, 0)')
    return max(abs(x - y) for x, y in zip(ra, rb)) <= 8      # ~3% per channel; below what editors see

def lcs_align(a, b):
    """Align two child lists by role; returns list of (ai|None, bi|None)."""
    ra, rb = [n['role'] for n in a], [n['role'] for n in b]
    m, n = len(ra), len(rb)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            dp[i][j] = dp[i+1][j+1] + 1 if ra[i] == rb[j] else max(dp[i+1][j], dp[i][j+1])
    out, i, j = [], 0, 0
    while i < m and j < n:
        if ra[i] == rb[j]: out.append((i, j)); i += 1; j += 1
        elif dp[i+1][j] >= dp[i][j+1]: out.append((i, None)); i += 1
        else: out.append((None, j)); j += 1
    out += [(k, None) for k in range(i, m)] + [(None, k) for k in range(j, n)]
    return out

def compare(live, wb, path, tol, findings, depth=0, sections_only=False):
    ls, ws = live.get('s', {}), wb.get('s', {})
    label = f"{path} <{live['role']}{(' ' + live['text'][:25] + '…') if live.get('text') else ''}>"
    if abs(live['rect']['h'] - wb['rect']['h']) > max(8, tol * 4) or abs(live['rect']['w'] - wb['rect']['w']) > max(8, tol * 4):
        findings.append((depth, 'SIZE', label, f"live {live['rect']['w']}×{live['rect']['h']}  wb {wb['rect']['w']}×{wb['rect']['h']}"))
    if sections_only:
        pass
    else:
        for k in PX_KEYS:
            a, b = px(ls.get(k)), px(ws.get(k))
            if (a or 0) != (b or 0) and abs((a or 0) - (b or 0)) > tol:
                findings.append((depth, 'BOX', label, f"{k}: live {ls.get(k, '0px')}  wb {ws.get(k, '0px')}"))
        for k in TYPE_KEYS:
            a, b = ls.get(k), ws.get(k)
            if a == b: continue
            if k in ('fontSize', 'lineHeight') and px(a) is not None and px(b) is not None and abs(px(a) - px(b)) <= (1 if k == 'fontSize' else tol): continue
            if k == 'fontFamily' and a and b and a.split(',')[0].strip(' "\'').lower() == b.split(',')[0].strip(' "\'').lower(): continue
            if live.get('text') or k not in ('fontSize', 'lineHeight'):
                findings.append((depth, 'TYPE', label, f"{k}: live {a}  wb {b}"))
        for k in LAYOUT_KEYS:
            a, b = ls.get(k), ws.get(k)
            if k == 'gridTemplateColumns':
                if len((a or '').split()) != len((b or '').split()): findings.append((depth, 'LAYOUT', label, f"grid columns: live {len((a or '').split())}  wb {len((b or '').split())}"))
            elif (a or 'block') != (b or 'block') and not (a in (None, 'block') and b in (None, 'block')):
                findings.append((depth, 'LAYOUT', label, f"{k}: live {a}  wb {b}"))
        for k in COLOR_KEYS:
            if not color_close(ls.get(k), ws.get(k)):
                findings.append((depth, 'COLOR', label, f"{k}: live {ls.get(k)}  wb {ws.get(k)}"))
        if live.get('img') and wb.get('img'):
            la, wa = live['rect']['w'] / max(live['rect']['h'], 1), wb['rect']['w'] / max(wb['rect']['h'], 1)
            if abs(la - wa) > 0.05: findings.append((depth, 'IMG', label, f"rendered aspect: live {la:.2f}  wb {wa:.2f}"))
    for ai, bi in lcs_align(live.get('kids', []), wb.get('kids', [])):
        if ai is None: findings.append((depth + 1, 'EXTRA', f"{path}/{bi}", f"wb has extra <{wb['kids'][bi]['role']}> {wb['kids'][bi].get('text', '')[:30]}"))
        elif bi is None: findings.append((depth + 1, 'MISSING', f"{path}/{ai}", f"live <{live['kids'][ai]['role']}> {live['kids'][ai].get('text', '')[:30]} not in wb"))
        elif not sections_only or depth == 0:
            compare(live['kids'][ai], wb['kids'][bi], f"{path}/{ai}", tol, findings, depth + 1, sections_only)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('live'); ap.add_argument('wb')
    ap.add_argument('--section', type=int, help='compare only this live section index (component gate)')
    ap.add_argument('--wb-section', type=int, default=0)
    ap.add_argument('--tol', type=float, default=2)
    ap.add_argument('--sections-only', action='store_true', help='Step 7 layout ledger: section count + heights only')
    ap.add_argument('--json', help='write findings here')
    a = ap.parse_args()
    L, W = json.load(open(a.live)), json.load(open(a.wb))
    findings = []
    if a.section is not None:
        compare(L['sections'][a.section], W['sections'][a.wb_section], f"s{a.section}", a.tol, findings)
    else:
        root_l, root_w = {'role': 'page', 'rect': {'w': L['viewport']['w'], 'h': L['viewport']['scrollHeight']}, 'kids': L['sections']}, \
                         {'role': 'page', 'rect': {'w': W['viewport']['w'], 'h': W['viewport']['scrollHeight']}, 'kids': W['sections']}
        if L['viewport']['w'] != W['viewport']['w']:
            print(f"ABORT: viewport width differs (live {L['viewport']['w']} vs wb {W['viewport']['w']}) — fix the capture, do not compare"); sys.exit(2)
        compare(root_l, root_w, '', a.tol, findings, sections_only=a.sections_only)
    findings.sort(key=lambda f: (f[0], f[1] not in ('MISSING', 'EXTRA', 'SIZE')))
    if a.json: json.dump([dict(depth=d, kind=k, node=n, detail=x) for d, k, n, x in findings], open(a.json, 'w'), indent=1)
    kinds = {}
    for d, k, n, x in findings:
        kinds[k] = kinds.get(k, 0) + 1
        print(f"{'  ' * d}[{k}] {n}  {x}")
    print(f"\n{len(findings)} findings: " + ', '.join(f'{k}={v}' for k, v in sorted(kinds.items())))
    sys.exit(1 if findings else 0)

if __name__ == '__main__':
    main()

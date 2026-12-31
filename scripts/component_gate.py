#!/usr/bin/env python3
"""component_gate.py - the Step 5 gate, and its ledger (recon/components.json).

  component_gate.py COMPONENT SLUG [--section N] [--wb-section M] [--no-capture]
  component_gate.py accept COMPONENT "why"     keep a difference on purpose, or a part with no band
  component_gate.py status                     every component the pages use; exit 1 if one is ungated

Gates one component on ONE page, at desktop, before it is used anywhere else:
  1. captures that page from the build into recon/gate/COMPONENT/ (its own folder,
     so it never collides with a page capture or another agent's gate),
  2. pairs the live section with the build section (by its text, then by structure),
  3. spec_conform.py on that pair, tolerance 2px,
  4. cuts both bands by their measured rects and scores them with parity.sh,
     with the blank control,
  5. appends the result to recon/components.json under a lock.

PASS = conformance clean, parity >= 90, and parity - blank >= 10. Exit 0 on PASS.

SLUG is the page that shows most of the component's variants. The page only has
to hold this component with the props of the live instance; the rest of it can
still be missing. The live section comes from --section, or from the component's
y-span for that page in recon/catalog.json. --no-capture scores the capture that
is already in recon/gate/COMPONENT/.

When the reference is a Figma frame (figma_ref.py) there is no live spec, so step 3 is
skipped: the component needs a y-span in recon/catalog.json and --wb-section, and
parity must reach 90 or the desktop target, whichever is lower.
"""
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import figma_ref
import ledger
import viewports
from spec_conform import lcs_align

FILE, LOCK = Path('recon/components.json'), Path('recon/.components.lock')
GATE, MARGIN, TOL = 90, 10, 2
TYPE = re.compile(r'"type":\s*"js\.([\w-]+)"')
IMPORT = re.compile(r'''(?:components/|['"]\.\./)([\w-]+)''')


def sh(*cmd, env=None, check=True):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env={**os.environ, **(env or {})})
    if check and r.returncode != 0:
        sys.exit(f"FAIL {' '.join(str(c) for c in cmd[:3])}...: {(r.stdout + r.stderr).strip()[-600:]}")
    return r


def files_of(component):
    """The component's own files and those of the components it imports."""
    todo, seen, out = {component}, set(), set()
    while todo:
        name = todo.pop()
        folder = Path('src/components') / name
        if name in seen or not folder.is_dir():
            continue
        seen.add(name)
        for f in folder.rglob('*'):
            if f.is_file() and f.name not in ('mocks.json', '.DS_Store'):
                out.add(f)
                if f.suffix in ('.jsx', '.tsx', '.js', '.ts'):
                    todo |= set(IMPORT.findall(f.read_text()))
    return sorted(out)


def fingerprint(component):
    h = hashlib.sha256()
    for f in files_of(component):
        h.update(f'{f} {hashlib.sha256(f.read_bytes()).hexdigest()}\n'.encode())
    return h.hexdigest()[:16]


def covers(component, slug):
    """Child components placed in this component's slots on the gate page: they
    are drawn inside the band that was scored, so the gate covers them too."""
    page = Path(f'pages/{slug}.json')
    if not page.exists():
        return []
    els = json.loads(page.read_text()).get('elements') or {}
    todo = [k for k, e in els.items() if e.get('type') == f'js.{component}']
    found, seen = set(), set()
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        for kids in (els.get(k, {}).get('slots') or {}).values():
            for kid in kids:
                t = els.get(kid, {}).get('type', '')
                if t.startswith('js.'):
                    found.add(t[3:])
                todo.append(kid)
    return sorted(found - {component})


def texts(node, out=None):
    out = set() if out is None else out
    t = re.sub(r'\s+', ' ', (node.get('text') or '')).strip().lower()
    if len(t) > 2:
        out.add(t)
    for k in node.get('kids') or []:
        texts(k, out)
    return out


def live_section(spec, component, slug, given):
    secs = spec['sections']
    if given is not None:
        if not 0 <= given < len(secs):
            sys.exit(f'FAIL --section {given}: the live spec has sections 0-{len(secs) - 1}')
        return given
    cat = json.loads(Path('recon/catalog.json').read_text()) if Path('recon/catalog.json').exists() else {}
    span = ((cat.get(component) or {}).get('regions') or {}).get(slug)
    if not span:
        sys.exit(f"FAIL recon/catalog.json has no regions entry for {component} on {slug}: add it (Step 2), or pass --section N")
    overlap = lambda s: min(span[1], s['rect']['y'] + s['rect']['h']) - max(span[0], s['rect']['y'])
    best = max(range(len(secs)), key=lambda i: overlap(secs[i]))
    if overlap(secs[best]) <= 0:
        sys.exit(f'FAIL no live section lies in y {span[0]}-{span[1]} on {slug}: check the regions entry, or pass --section N')
    return best


def pair(L, W, n, given):
    """The build section that renders live section n."""
    ws = W['sections']
    if not ws:
        sys.exit('FAIL the build spec has no sections: the page rendered nothing')
    if given is not None:
        if not 0 <= given < len(ws):
            sys.exit(f'FAIL --wb-section {given}: the build spec has sections 0-{len(ws) - 1}')
        return given, 'given'
    want = texts(L['sections'][n])
    if want:
        score = lambda s: len(want & texts(s)) / len(want | texts(s))
        ranked = sorted(range(len(ws)), key=lambda i: -score(ws[i]))
        top = score(ws[ranked[0]])
        if top >= 0.5 and (len(ranked) == 1 or score(ws[ranked[1]]) < top):
            return ranked[0], 'by text'
    for ai, bi in lcs_align(L['sections'], ws):
        if ai == n and bi is not None:
            return bi, 'by structure'
    sys.exit(f'FAIL no build section matches live section {n}: is the component on this page with the live copy? Otherwise pass --wb-section M')


def capture(component, slug, out):
    project = json.loads(Path('recon/project.json').read_text()) if Path('recon/project.json').exists() else {}
    tpl = project.get('previewUrl')
    if not tpl:
        sys.exit('FAIL recon/project.json has no previewUrl (Step 6.5)')
    session = re.sub(r'[^A-Za-z0-9]', '', Path.cwd().name) + f'-gate-{component}'
    mode = '--wb' if project.get('harness') is False else '--harness'
    r = sh(HERE / 'capture.sh', session, slug, tpl.replace('{slug}', slug), 'desktop', mode, '--short-ok',
           env={'OUTDIR': str(out), 'SPECDIR': str(out)}, check=False)
    sh('agent-browser', '--session', session, 'close', check=False)
    if r.returncode != 0:
        sys.exit(f"FAIL capture of {slug} for {component}: {(r.stdout + r.stderr).strip()[-600:]}")


def band(png, rect, width, dest):
    """Cut one section out of a full-page capture. Returns its height."""
    got = int(sh('vipsheader', '-f', 'width', png).stdout)
    if got != width:
        sys.exit(f'FAIL {png} is {got}px wide, not {width}: fix the capture, do not score')
    total = int(sh('vipsheader', '-f', 'height', png).stdout)
    y = max(0, int(round(rect['y'])))
    h = min(int(round(rect['h'])), total - y)
    if h < 2:
        sys.exit(f'FAIL the section at y {y} in {png} is {h}px tall: it rendered nothing')
    sh('vips', 'crop', png, dest, 0, y, width, h)
    return h


def figma_section(component, slug):
    """A frame has no DOM: its section is the component's y-span on that page."""
    cat = json.loads(Path('recon/catalog.json').read_text()) if Path('recon/catalog.json').exists() else {}
    span = ((cat.get(component) or {}).get('regions') or {}).get(slug)
    if not span:
        sys.exit(f'FAIL recon/catalog.json has no regions entry for {component} on {slug}: add its y-span in the frame')
    return {'rect': {'y': span[0], 'h': span[1] - span[0]}}


def conform(live_spec, wb_spec, n, m, out):
    r = sh(sys.executable, HERE / 'spec_conform.py', live_spec, wb_spec, '--section', n, '--wb-section', m, '--tol', TOL, check=False)
    (out / 'conform.txt').write_text(r.stdout + r.stderr)
    if r.returncode not in (0, 1):
        sys.exit(f"FAIL spec_conform.py: {(r.stdout + r.stderr).strip()[-600:]}")
    return [line for line in r.stdout.splitlines() if re.match(r'\s*\[[A-Z]+\]', line)]


def gate(a):
    c, slug = a.component, a.slug
    if not (Path('src/components') / c).is_dir():
        sys.exit(f'FAIL src/components/{c} does not exist')
    out = Path('recon/gate') / c
    out.mkdir(parents=True, exist_ok=True)
    live_spec, live_png = Path(f'recon/spec/{slug}.desktop.json'), Path(f'recon/screens/desktop/{slug}.png')
    wb_spec, wb_png = out / f'{slug}.wb.desktop.json', out / f'{slug}.png'
    figma = figma_ref.frames() is not None
    for f in (live_png,) if figma else (live_spec, live_png):
        if not f.exists():
            sys.exit(f'FAIL missing {f}: capture the live page first (Step 1)')
    if not a.no_capture:
        capture(c, slug, out)
    for f in (wb_spec, wb_png):
        if not f.exists():
            sys.exit(f'FAIL missing {f}: run without --no-capture')
    W = json.loads(wb_spec.read_text())
    if figma:
        L, n, goal = {'sections': [figma_section(c, slug)]}, 0, min(GATE, viewports.target(viewports.load(), 'desktop', slug))
        if a.wb_section is None:
            for i, s in enumerate(W['sections']):
                print(f"  build section {i}: y {s['rect']['y']}, {s['rect']['h']}px, {' | '.join(sorted(texts(s)))[:90]}")
            sys.exit('FAIL a Figma frame has no sections to pair with: pass --wb-section with a number from this list')
    else:
        L, goal = json.loads(live_spec.read_text()), GATE
        n = live_section(L, c, slug, a.section)
    m, how = pair(L, W, n, a.wb_section)

    findings = [] if figma else conform(live_spec, wb_spec, n, m, out)

    width = int(viewports.load()['viewports']['desktop']['width'])
    ink = os.environ.get('INK') or (ledger.read().get('_ceiling') or {}).get('ink') or ''
    with tempfile.TemporaryDirectory(prefix='gate.') as t:
        lh = band(live_png, L['sections'][n]['rect'], width, f'{t}/live.png')
        wh = band(wb_png, W['sections'][m]['rect'], width, f'{t}/wb.png')
        h = min(lh, wh)                                   # crop to the shorter, never pad
        sh('vips', 'crop', f'{t}/live.png', f'{t}/ln.png', 0, 0, width, h)
        sh('vips', 'crop', f'{t}/wb.png', f'{t}/bn.png', 0, 0, width, h)
        sh('vips', 'black', f'{t}/c.v', width, h, '--bands', 3)
        sh('vips', 'linear', f'{t}/c.v', f'{t}/blank.png', '0 0 0', '255 255 255')
        env = {'INK': ink} if ink else {}
        score = float(sh(HERE / 'parity.sh', f'{t}/ln.png', f'{t}/bn.png', env=env).stdout.strip() or 0)
        blank = float(sh(HERE / 'parity.sh', f'{t}/ln.png', f'{t}/blank.png', env=env).stdout.strip() or 0)
        sh('vips', 'arrayjoin', f'{t}/ln.png {t}/bn.png', out / 'sbs.png', '--across', 2, '--shim', 24, '--background', '120 120 120', check=False)

    failed = []
    if findings:
        failed.append(f"conform ({len(findings)} finding{'s' if len(findings) != 1 else ''})")
    if score < goal:
        failed.append(f'parity {score} < {goal}')
    if score - blank < MARGIN:
        failed.append(f'margin {round(score - blank, 2)} < {MARGIN}')
    verdict = 'FAIL' if failed else 'PASS'
    entry = {'verdict': verdict, 'slug': slug, 'section': n, 'wbSection': m, 'paired': how,
             'conform': None if figma else len(findings), 'parity': score, 'blank': blank, 'heightLive': lh, 'heightBuild': wh,
             'covers': covers(c, slug), 'inputs': fingerprint(c), 'ts': time.strftime('%FT%TZ', time.gmtime())}
    with ledger.edit(FILE, LOCK) as d:
        d.setdefault(c, []).append(entry)

    print(f'{verdict} {c} on {slug}: ' + (', '.join(failed) if failed else 'picture only, no conformance' if figma else 'conform clean') +
          f'; parity {score} (blank {blank}, margin {round(score - blank, 2)}); live section {n} = build section {m} ({how}); height live {lh} build {wh}')
    for line in findings[:8]:
        print('  ' + line.strip())
    if failed:
        print(('' if figma else f'  fix list: {out}/conform.txt') + f'  side by side: {out}/sbs.png')
    return 0 if verdict == 'PASS' else 1


def state(d, c):
    hist = d.get(c) or []
    if not hist:
        return 'NEVER', ''
    last = hist[-1]
    if last.get('accepted'):
        return 'ACCEPTED', last['accepted']
    if last.get('verdict') != 'PASS':
        return 'FAIL', f"on {last.get('slug')}: {last.get('conform') or 0} findings, parity {last.get('parity')}"
    note = f"on {last['slug']}, parity {last['parity']}"
    if last.get('inputs') != fingerprint(c):
        note += '; changed since its gate (the page passes cover the change)'
    return 'PASS', note


def status():
    d = ledger.read(FILE)
    used = set()
    for folder in ('pages', 'page-templates'):
        for p in Path(folder).glob('*.json'):
            used |= set(TYPE.findall(p.read_text()))
    if not used:
        print('no component is used on a page yet')
        return 0
    states = {c: state(d, c) for c in used}
    parent = {}
    for c, (s, _) in states.items():
        if s in ('PASS', 'ACCEPTED'):
            for kid in (d[c][-1].get('covers') or []):
                parent.setdefault(kid, c)
    bad = 0
    for c in sorted(used):
        s, note = states[c]
        if s == 'NEVER' and c in parent:
            s, note = 'COVERED', f'inside {parent[c]}'
        bad += s in ('NEVER', 'FAIL')
        print(f'{s:<9}{c}  {note}')
    print(f'{len(used) - bad}/{len(used)} components gated' + ('' if not bad else f'; {bad} left: scripts/component_gate.py COMPONENT SLUG'))
    return 1 if bad else 0


def main():
    argv = sys.argv[1:]
    if argv[:1] == ['status'] and len(argv) == 1:
        return status()
    if argv[:1] == ['accept'] and len(argv) == 3:
        with ledger.edit(FILE, LOCK) as d:
            hist = d.setdefault(argv[1], [])
            hist.append({**(hist[-1] if hist else {}), 'accepted': argv[2], 'ts': time.strftime('%FT%TZ', time.gmtime())})
        print(f'ACCEPTED {argv[1]}: {argv[2]}')
        return 0
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('component'); ap.add_argument('slug')
    ap.add_argument('--section', type=int); ap.add_argument('--wb-section', type=int)
    ap.add_argument('--no-capture', action='store_true')
    return gate(ap.parse_args(argv))


if __name__ == '__main__':
    sys.exit(main())

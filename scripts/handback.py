#!/usr/bin/env python3
"""handback.py - what a fleet agent hands back, as a file the lead can merge.

  handback.py check [ROLE]    is recon/handback/ROLE.json complete? (all of them without ROLE)
  handback.py merge           every finding, grouped by the file it is in, most reported first
  handback.py --selftest

recon/handback/<role>.json, written by the agent, committed by the agent:

  {"role": "hero",
   "commits": ["3f2a1bc"],
   "components": ["heroBanner", "tileGrid"],
   "pages": ["home"],
   "findings": [
     {"target": "src/global.css",
      "problem": ".prose p has margin-top 20px, live has 0",
      "probe": {"change": ".prose > p{margin-top:0}", "slug": "practices", "viewport": "desktop",
                "before": 81.43, "after": 99.77}}],
   "residuals": [{"slug": "home", "viewport": "desktop", "note": "licensed font, recorded as a ceiling"}],
   "lessons": ["..."]}

A finding is a bug in a file the agent does not own. It needs a probe: the
candidate change injected at capture time, and the score before and after. The
probe is what makes it actionable, and two agents handing back the same probe is
how one global fix lands once instead of once per page. Gate numbers are not
repeated here: they are in recon/components.json and recon/parity.json.
"""
import json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import guard

DIR = Path('recon/handback')
LISTS = ('commits', 'components', 'pages', 'findings', 'residuals', 'lessons')


def problems(path):
    try:
        d = json.loads(path.read_text())
    except ValueError as ex:
        return [f'not valid JSON ({ex})']
    out = []
    if d.get('role') != path.stem:
        out.append(f'"role" must be "{path.stem}", the file name')
    for k in LISTS:
        if not isinstance(d.get(k, []), list):
            out.append(f'"{k}" must be a list')
    for i, f in enumerate(d.get('findings') or []):
        where = f'findings[{i}]'
        if not isinstance(f, dict) or not f.get('target') or not f.get('problem'):
            out.append(f'{where}: needs "target" (the file) and "problem"'); continue
        p = f.get('probe') or {}
        if not p.get('change') or not p.get('slug'):
            out.append(f'{where}: needs a probe with "change" and "slug": inject the change at capture time and score it')
        if not all(isinstance(p.get(k), (int, float)) for k in ('before', 'after')):
            out.append(f'{where}: the probe needs the score "before" and "after" as numbers')
    for i, r in enumerate(d.get('residuals') or []):
        if not isinstance(r, dict) or not r.get('slug') or not r.get('note'):
            out.append(f'residuals[{i}]: needs "slug" and "note"')
    return out


def check(role=None):
    files = [DIR / f'{role}.json'] if role else sorted(DIR.glob('*.json'))
    if not files or not all(f.exists() for f in files):
        print(f'no hand-back in {DIR}' + (f' for {role}' if role else '')); return 1
    bad = 0
    for f in files:
        found = problems(f)
        bad += bool(found)
        print(('INCOMPLETE ' if found else 'OK ') + str(f))
        for line in found:
            print('  ' + line)
    return 1 if bad else 0


def merge():
    roles = guard.load_owners() or {}
    groups = {}
    for f in sorted(DIR.glob('*.json')):
        if problems(f):
            print(f'SKIPPED {f}: incomplete (scripts/handback.py check {f.stem})'); continue
        for x in json.loads(f.read_text()).get('findings') or []:
            change = re.sub(r'\s+', '', x['probe']['change']).lower()
            g = groups.setdefault((x['target'], change), {'target': x['target'], 'change': x['probe']['change'], 'reports': []})
            g['reports'].append({'role': f.stem, 'problem': x['problem'], **{k: x['probe'].get(k) for k in ('slug', 'viewport', 'before', 'after')}})
    if not groups:
        print('no findings handed back'); return 0
    gain = lambda g: sum(r['after'] - r['before'] for r in g['reports']) / len(g['reports'])
    for g in sorted(groups.values(), key=lambda g: (-len({r['role'] for r in g['reports']}), -gain(g))):
        who = sorted({r['role'] for r in g['reports']})
        print(f"{g['target']}  (owner: {guard.owner_of(g['target'], roles)})  reported by {len(who)}: {', '.join(who)}  mean gain {gain(g):+.2f}")
        print(f"  change: {g['change']}")
        for r in g['reports']:
            print(f"  {r['role']}: {r['slug']} {r.get('viewport') or 'desktop'} {r['before']} -> {r['after']}  {r['problem']}")
    print('Apply each with its probe numbers, commit, then tell every running agent that scores taken before the commit are void.')
    return 0


def selftest():
    import contextlib, io, os
    quiet = lambda: contextlib.redirect_stdout(io.StringIO())
    with tempfile.TemporaryDirectory() as t:
        os.chdir(t); DIR.mkdir(parents=True)
        probe = lambda before, after, change='.prose > p{margin-top:0}': {'change': change, 'slug': 'practices', 'viewport': 'desktop', 'before': before, 'after': after}
        (DIR / 'a.json').write_text(json.dumps({'role': 'a', 'findings': [{'target': 'src/global.css', 'problem': 'prose margin', 'probe': probe(81.43, 99.77)}]}))
        (DIR / 'b.json').write_text(json.dumps({'role': 'b', 'findings': [{'target': 'src/global.css', 'problem': 'p margin', 'probe': probe(70, 88, '.prose>p { margin-top:0 }')},
                                                                         {'target': 'src/components/card/index.jsx', 'problem': 'body prop unread', 'probe': probe(60, 61, 'n/a')}]}))
        with quiet():
            assert check() == 0
        (DIR / 'c.json').write_text(json.dumps({'role': 'x', 'findings': [{'target': 'src/global.css', 'problem': 'no probe'}]}))
        with quiet():
            assert len(problems(DIR / 'c.json')) == 3 and check('c') == 1 and check('a') == 0 and check('nobody') == 1
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert merge() == 0
        out = buf.getvalue().splitlines()
        assert out[0].startswith('SKIPPED') and 'reported by 2: a, b' in out[1] and 'src/global.css' in out[1], out[:2]
        os.chdir('/')
    print('handback selftest ok')
    return 0


def main():
    cmd, *a = sys.argv[1:] or ['']
    if cmd == 'check' and len(a) <= 1: return check(*a)
    if cmd == 'merge' and not a: return merge()
    if cmd == '--selftest': return selftest()
    sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main())

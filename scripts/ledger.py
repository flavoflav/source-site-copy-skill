#!/usr/bin/env python3
"""ledger.py - the pass rule, and every hand-made change to recon/parity.json.

  ledger.py ceiling SLUG[@WIDTH] VALUE "why"   accept a score this page view cannot beat
  ledger.py skip-text SLUG "words"             live copy left out on purpose
  ledger.py skip-images SLUG COUNT "why"       live images left out on purpose
  ledger.py void SLUG WIDTH                    the last check gave no result: check again

Changes take the same lock as measure.sh, so agents can run this at the same time.
"""
import json, os, sys, time
from contextlib import contextmanager
from pathlib import Path

FILE, LOCK = Path('recon/parity.json'), Path('recon/.parity.lock')


STALE = 60   # seconds. A writer holds the lock for milliseconds; an older one was left by a killed process.


def read(file=FILE):
    return json.loads(file.read_text()) if file.exists() else {}


@contextmanager
def edit(file=FILE, lock=LOCK):
    """Read, change and replace a ledger file under its lock. component_gate.py
    uses this for recon/components.json with a lock of its own."""
    for _ in range(100):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > STALE:
                    lock.rmdir()
                    continue
            except OSError:
                pass
            time.sleep(0.2)
    else:
        sys.exit(f'{lock} is still held after 20s; this change is NOT recorded, run it again')
    try:
        d = read(file)
        yield d
        tmp = file.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(d, indent=1))
        os.replace(tmp, file)
    finally:
        lock.rmdir()


def last(ledger, slug, width):
    return next((e for e in reversed(ledger.get(slug) or []) if e.get('width') == width), None)


def ceiling(ledger, slug, width):
    c = ledger.get('ceilings') or {}
    return c.get(f'{slug}@{width}') or c.get(slug)


def judge(entry, target, cap):
    """(verdict, failed gates) for one ledger entry, by today's target and ceiling.

    PASS, STOP (only the score is short, and it sits at a recorded ceiling), FAIL
    or VOID. measure.sh, next_pages.py and build_dashboard.py all ask here.
    """
    score, blank, self_, height = (entry.get(k) for k in ('parity', 'blank', 'self', 'heightDeltaPct'))
    if entry.get('void') or None in (score, blank, self_, height) or self_ <= 99.9 or score - blank < 10:
        return 'VOID', ['controls']
    gates = entry.get('gates') or {}
    failed = [] if score >= target else ['score']
    # A low target forgives styling, never a missing section, and a dropped
    # section is 6-20% of a page: so 3% below a target of 97, else 10%.
    if abs(height) > (3 if target < 97 else 10):
        failed.append('height')
    failed += [k for k in ('content', 'text', 'images') if not gates.get(k, True)]
    if not failed:
        return 'PASS', []
    # Within 2 either way: far above the ceiling means the ceiling is wrong.
    if failed == ['score'] and cap and abs(score - cap['value']) <= 2:
        return 'STOP', failed
    return 'FAIL', failed


def main():
    cmd, *a = sys.argv[1:] or ['']
    try:
        if cmd == 'ceiling':
            key, value, why = a
            with edit() as d:
                d.setdefault('ceilings', {})[key] = {'value': float(value), 'reason': why}
        elif cmd == 'skip-text':
            slug, words = a
            with edit() as d:
                d.setdefault('textExceptions', {}).setdefault(slug, []).append(words)
        elif cmd == 'skip-images':
            slug, n, why = a
            with edit() as d:
                d.setdefault('imageExceptions', {})[slug] = {'count': int(n), 'reason': why}
        elif cmd == 'void':
            slug, width = a
            with edit() as d:
                if e := last(d, slug, int(width)):
                    e.update(void=True, inputs='')
        else:
            sys.exit(__doc__)
    except ValueError:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
